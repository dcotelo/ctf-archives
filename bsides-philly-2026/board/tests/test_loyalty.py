import re
import struct
import subprocess
import zipfile

import pytest

from challenges.key.gen import IMAGE as GCC_IMAGE
from challenges.loyalty import gen
from lib.config import load_flags
from lib.testing import (MAX_FILE, assert_deterministic, assert_not_plain, assert_size_ok,
                         build_and_solve)

FLAGS = load_flags(__file__.rsplit("/tests/", 1)[0] + "/event.env.example")
ABIS = ("arm64-v8a", "x86_64")
LIBS = [f"lib/{abi}/libloyalty.so" for abi in ABIS]
JNI_SYMBOL = "Java_example_pretzelworks_loyalty_AdminGate_adminToken"
# Network, file-write and process APIs the app must never reference.
DEX_FORBIDDEN = (b"Ljava/net/", b"Ljavax/net/", b"Landroid/net/", b"Lokhttp3/",
                 b"Ljava/io/FileOutputStream;", b"Ljava/io/FileWriter;", b"openFileOutput",
                 b"Ljava/lang/Runtime;", b"Ljava/lang/ProcessBuilder;", b"WebView")
# gcc:14.2.0 per-platform manifests: amd64 is the one challenges/key pins; arm64 runs
# natively on Apple Silicon (an amd64 host needs qemu binfmt for it).
GCC_IMAGES = {"x86_64": ("linux/amd64", GCC_IMAGE),
              "arm64-v8a": ("linux/arm64", "gcc:14.2.0@sha256:"
                            "ab78e7a512cead0e90364bb21f91c299a913e8b19fc481bf700d97218524f46d")}
NATIVE_FORBIDDEN = (b"socket", b"connect", b"open", b"write", b"exec", b"fork", b"dlopen")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("loyalty")
    files, answer = build_and_solve("loyalty", tmp, FLAGS)
    assert [f.name for f in files] == [gen.APK]
    with zipfile.ZipFile(files[0]) as zf:
        members = {i.filename: zf.read(i) for i in zf.infolist()}
    return {"files": files, "answer": answer, "members": members, "tmp": tmp}


def _utf16(s: str) -> bytes:
    return s.encode("utf-16-le")


def _elf_sections(elf: bytes) -> dict[str, tuple[int, int, int, int]]:
    """name -> (offset, size, link, entsize) for an ELF64 little-endian file."""
    shoff, = struct.unpack_from("<Q", elf, 0x28)
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", elf, 0x3A)
    heads = [struct.unpack_from("<IIQQQQIIQQ", elf, shoff + i * shentsize) for i in range(shnum)]
    strtab = heads[shstrndx]
    names = elf[strtab[4]:strtab[4] + strtab[5]]
    out = {}
    for h in heads:
        name = names[h[0]:names.index(b"\0", h[0])].decode()
        out[name] = (h[4], h[5], h[6], h[9])
    return out


def _dynsyms(elf: bytes) -> list[tuple[str, int]]:
    """(name, section index) for every .dynsym entry."""
    secs = _elf_sections(elf)
    off, size, link, ent = secs[".dynsym"]
    str_off = list(secs.values())[link][0]
    out = []
    for i in range(1, size // ent):
        name_off, _info, _other, shndx = struct.unpack_from("<IBBH", elf, off + i * ent)
        start = str_off + name_off
        out.append((elf[start:elf.index(b"\0", start)].decode(), shndx))
    return out


def _needed(elf: bytes) -> list[int]:
    off, size, _link, _ent = _elf_sections(elf)[".dynamic"]
    tags = [struct.unpack_from("<qQ", elf, off + i) for i in range(0, size, 16)]
    return [val for tag, val in tags if tag == 1]  # DT_NEEDED


def _docker(image: str, *args: str, stdin: bytes | None = None, timeout: int = 300):
    return subprocess.run(["docker", "run", "--rm", "-i", "--platform", "linux/amd64",
                           "--network", "none", "--entrypoint", "sh", image, "-c", *args],
                          input=stdin, capture_output=True, timeout=timeout)


def test_loyalty_solves(built):
    assert built["answer"] == FLAGS.loyalty
    assert gen.token(FLAGS) == FLAGS.loyalty


def test_loyalty_apk_shape(built):
    members = built["members"]
    names = list(members)
    assert names[:2] == ["AndroidManifest.xml", "classes.dex"]
    assert "resources.arsc" in names
    assert [n for n in names if n.startswith("lib/")] == LIBS
    with zipfile.ZipFile(built["files"][0]) as zf:
        assert zf.getinfo("resources.arsc").compress_type == zipfile.ZIP_STORED
    check = _docker(gen.builder(),
                    "cat > /tmp/a.apk && java -jar /opt/build-tools/lib/apksigner.jar verify "
                    "--min-sdk-version 24 --print-certs /tmp/a.apk && "
                    "aapt2 dump badging /tmp/a.apk && zipalign -c 4 /tmp/a.apk",
                    stdin=built["files"][0].read_bytes())
    assert check.returncode == 0, check.stderr.decode() + check.stdout.decode()
    out = check.stdout.decode()
    assert "Signer #1 certificate DN: CN=Pretzel Works Mobile" in out
    assert f"package: name='{gen.PACKAGE}'" in out
    assert f"launchable-activity: name='{gen.PACKAGE}.MainActivity'" in out
    assert "application-label:'Pretzel Points'" in out
    assert "native-code: 'arm64-v8a' 'x86_64'" in out
    assert "uses-permission" not in out


def test_loyalty_secret_native(built):
    members = built["members"]
    body = FLAGS.body("loyalty")
    for name in LIBS:
        assert name in members, name
    for name, data in members.items():
        for needle in (body, FLAGS.loyalty):
            assert needle.encode() not in data, name
            assert _utf16(needle) not in data, name
    assert_not_plain(built["files"], body)
    # The Java side names the endpoint and the native method; the token is not in it.
    dex = b"".join(v for k, v in members.items() if re.fullmatch(r"classes\d*\.dex", k))
    for needle in (gen.ADMIN_PATH, "adminToken", "loyalty", gen.TOKEN_HEADER):
        assert needle.encode() in dex, needle


def test_loyalty_tables_in_native(built):
    """Both ABIs carry the same per-event table in .data; the routine over it, keyed by
    the route the Java passes in, gives the flag, and any other route does not."""
    t = gen.tables(FLAGS)
    assert gen.derive(t, gen.ADMIN_PATH) == FLAGS.loyalty.encode()
    tok = FLAGS.loyalty.encode()
    for route in (*gen.PUBLIC_PATHS, gen.ADMIN_PATH + "/", gen.ADMIN_PATH[:-1] + "x", "/"):
        # A wrong route must stay wrong to the end, not fall back in step after a few bytes.
        out = gen.derive(t, route)
        assert len(out) == len(tok) and sum(a == b for a, b in zip(out, tok)) <= len(tok) // 4
    assert gen.derive(t, "") == b""
    for name in LIBS:
        elf = built["members"][name]
        off, size, _l, _e = _elf_sections(elf)[".data"]
        assert t.blob() in elf[off:off + size], name
        assert sorted(t.perm) == list(range(len(t.perm))) and t.perm != sorted(t.perm)


@pytest.mark.parametrize("abi", ABIS)
def test_loyalty_jni_call_returns_flag(built, tmp_path, abi):
    """Load each ABI's library in a glibc container of that architecture with a stub
    JNIEnv and call the exported JNI function, the way the app's
    AdminGate.adminToken(ADMIN_PATH) would. The library has no imports, so glibc's
    loader takes it as it is."""
    platform, image = GCC_IMAGES[abi]
    so = tmp_path / "libloyalty.so"
    so.write_bytes(built["members"][f"lib/{abi}/libloyalty.so"])
    harness = r"""
#include <dlfcn.h>
#include <stdio.h>
static const char *get_utf(void **env, void *s, void *copy) { return (const char *)s; }
static void rel_utf(void **env, void *s, const char *c) {}
static void *new_utf(void **env, const char *c) { printf("%s\n", c); return (void *)c; }
int main(int argc, char **argv) {
    static void *table[300];
    table[167] = (void *)new_utf; table[169] = (void *)get_utf; table[170] = (void *)rel_utf;
    void *env = table;
    void *h = dlopen("/so/libloyalty.so", RTLD_NOW);
    if (!h) { fprintf(stderr, "%s\n", dlerror()); return 2; }
    void *(*fn)(void **, void *, void *) = dlsym(h, argv[1]);
    if (!fn) return 3;
    return fn((void **)&env, 0, argv[2]) ? 0 : 4;
}
"""
    run = subprocess.run(
        ["docker", "run", "--rm", "-i", "--platform", platform, "--network", "none",
         "-v", f"{tmp_path}:/so:ro", "--entrypoint", "sh", image, "-c",
         'cat > /tmp/h.c && gcc -o /tmp/h /tmp/h.c && /tmp/h "$0" "$1" && /tmp/h "$0" "$2"',
         JNI_SYMBOL, gen.ADMIN_PATH, gen.PUBLIC_PATHS[0]],
        input=harness.encode(), capture_output=True, timeout=300)
    assert run.returncode == 0, run.stderr.decode()
    right, wrong = run.stdout.decode(errors="replace").splitlines()
    assert right == FLAGS.loyalty
    assert wrong != FLAGS.loyalty and FLAGS.body("loyalty") not in wrong


def test_loyalty_inert(built):
    members = built["members"]
    manifest = members["AndroidManifest.xml"]
    for word in ("permission", "INTERNET"):
        assert word.encode() not in manifest and _utf16(word) not in manifest, word
    dex = b"".join(v for k, v in members.items() if k.endswith(".dex"))
    for word in DEX_FORBIDDEN:
        assert word not in dex, word
    for name in LIBS:
        elf = members[name]
        syms = _dynsyms(elf)
        assert [s for s, shndx in syms if shndx == 0] == [], f"{name} imports symbols"
        assert [s for s, _ in syms] == [JNI_SYMBOL], syms
        assert _needed(elf) == [], f"{name} links other libraries"
        for word in NATIVE_FORBIDDEN:
            assert word not in elf.lower(), (name, word)
    # No system-call instruction anywhere in the native code: its only way out is
    # the JNIEnv the VM hands it.
    for name, pat in (("lib/arm64-v8a/libloyalty.so", r"\bsvc\b"),
                      ("lib/x86_64/libloyalty.so", r"\b(syscall|sysenter|int)\b")):
        dis = _docker(gen.builder(), "cat > /tmp/l.so && llvm-objdump -d /tmp/l.so",
                      stdin=members[name])
        assert dis.returncode == 0, dis.stderr
        text = dis.stdout.decode()
        assert f"<{JNI_SYMBOL}>:" in text, "disassembly did not reach the JNI function"
        assert not re.search(pat, text), name


def test_loyalty_size(built):
    assert_size_ok(built["files"])
    assert built["files"][0].stat().st_size <= MAX_FILE * 0.85


def test_loyalty_build_pinned():
    src = (gen.HERE / "Dockerfile").read_text()
    assert re.search(r"^FROM --platform=linux/amd64 \S+@sha256:[0-9a-f]{64}$", src, re.M)
    assert len(re.findall(r"\b[0-9a-f]{64}\b", src)) >= 4  # base digest + three SDK zips
    assert "SOURCE_DATE_EPOCH" in src
    script = (gen.APP / "build.sh").read_text()
    for flag in ("-ffile-prefix-map", "--build-id=none", "-nostdlib", "--no-undefined"):
        assert flag in script, flag


def test_loyalty_deterministic(tmp_path):
    assert_deterministic("loyalty", tmp_path, FLAGS)
