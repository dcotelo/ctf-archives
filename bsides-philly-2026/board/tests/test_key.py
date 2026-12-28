import re
import struct
import subprocess
import zipfile
from pathlib import Path

import pytest
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from challenges.key import gen
from lib.config import load_flags
from lib.testing import (MAX_FILE, assert_deterministic, assert_not_plain, assert_size_ok,
                         build_and_solve)

FLAGS = load_flags(__file__.rsplit("/tests/", 1)[0] + "/event.env.example")
FORBIDDEN = (b"socket", b"connect", b"execve", b"fork", b"ptrace")
ALLOWED_SYSCALLS = {1, 60, 231}  # write, exit, exit_group


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("key")
    files, answer = build_and_solve("key", tmp, FLAGS)
    assert [f.name for f in files] == [gen.ARCHIVE]
    with zipfile.ZipFile(files[0]) as zf:
        assert [i.filename for i in zf.infolist()] == [gen.IMPLANT, gen.BACKUP]
        pwd = FLAGS.leak.encode()
        elf, enc = zf.read(gen.IMPLANT, pwd=pwd), zf.read(gen.BACKUP, pwd=pwd)
    path = tmp / gen.IMPLANT
    path.write_bytes(elf)
    path.chmod(0o755)
    return {"files": files, "answer": answer, "elf": elf, "enc": enc, "path": path,
            "key": gen.aes_key(FLAGS)}


def _sections(elf: bytes) -> dict[str, tuple[int, int]]:
    shoff, = struct.unpack_from("<Q", elf, 0x28)
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", elf, 0x3A)
    heads = [struct.unpack_from("<IIQQQQIIQQ", elf, shoff + i * shentsize) for i in range(shnum)]
    strtab = heads[shstrndx]
    names = elf[strtab[4]:strtab[4] + strtab[5]]
    out = {}
    for h in heads:
        name = names[h[0]:names.index(b"\0", h[0])].decode()
        out[name] = (h[4], h[5])
    return out


def _strings(data: bytes) -> list[bytes]:
    return re.findall(rb"[\x20-\x7e]{4,}", data)


def _docker(*args: str, stdin: bytes | None = None, timeout: int = 120):
    return subprocess.run(["docker", "run", "--rm", "--platform", "linux/amd64", *args],
                          input=stdin, capture_output=True, timeout=timeout)


def test_key_solves(built):
    assert built["answer"] == FLAGS.key
    assert_size_ok(built["files"])
    assert built["files"][0].stat().st_size <= MAX_FILE * 0.5


def test_key_zip_needs_step2(built):
    with zipfile.ZipFile(built["files"][0]) as zf:
        implant = zf.getinfo(gen.IMPLANT)
        backup = zf.getinfo(gen.BACKUP)
        # Deflated, so the well-known ELF header is no known plaintext for bkcrack.
        assert implant.compress_type == zipfile.ZIP_DEFLATED
        for info in (implant, backup):
            assert info.flag_bits & 1
            for pwd in (b"", FLAGS.body("leak").encode(), FLAGS.patient_zero.encode(),
                        FLAGS.key.encode(), FLAGS.leak.upper().encode(), b"infected"):
                with pytest.raises(RuntimeError):
                    zf.read(info, pwd=pwd)
        assert zf.read(implant, pwd=FLAGS.leak.encode()) == built["elf"]


def test_key_elf_shape(built):
    elf = built["elf"]
    assert elf[:4] == b"\x7fELF" and elf[4] == 2 and elf[5] == 1  # 64-bit little endian
    e_type, e_machine = struct.unpack_from("<HH", elf, 16)
    assert e_type == 2 and e_machine == 62  # static ET_EXEC, x86-64
    phoff, = struct.unpack_from("<Q", elf, 0x20)
    phentsize, phnum = struct.unpack_from("<HH", elf, 0x36)
    ptypes = {struct.unpack_from("<I", elf, phoff + i * phentsize)[0] for i in range(phnum)}
    assert 3 not in ptypes and 2 not in ptypes  # no PT_INTERP, no PT_DYNAMIC
    secs = _sections(elf)
    assert ".symtab" not in secs and ".dynsym" not in secs, "must be stripped and static"
    assert ".note.gnu.build-id" not in secs


def test_key_inert(built):
    low = built["elf"].lower()
    for word in FORBIDDEN:
        assert word not in low, word
        assert not any(word in s.lower() for s in _strings(built["elf"])), word
    # Every syscall in the code is write or exit.
    dis = _docker("-i", "--network", "none", "--entrypoint", "sh", gen.IMAGE, "-c",
                  "cat > /tmp/i && objdump -d --no-show-raw-insn /tmp/i",
                  stdin=built["elf"])
    assert dis.returncode == 0, dis.stderr
    lines = dis.stdout.decode().splitlines()
    sites = [i for i, ln in enumerate(lines) if re.search(r"\tsyscall\s*$", ln)]
    assert sites, "expected raw syscalls (no libc)"
    for i in sites:
        nums = [int(m.group(1), 16) for ln in lines[max(0, i - 8):i]
                if (m := re.search(r"mov\s+\$0x([0-9a-f]+),%eax", ln))]
        assert nums and nums[-1] in ALLOWED_SYSCALLS, lines[max(0, i - 8):i + 1]
    run = _docker("--network", "none", "--read-only", "--cap-drop", "ALL",
                  "-v", f"{built['path']}:/implant:ro", "--entrypoint", "timeout",
                  gen.IMAGE, "2", "/implant")
    assert run.returncode == 0, (run.returncode, run.stderr)
    out = run.stdout.decode()
    assert "PretzelLock" in out
    assert built["key"].hex() not in out.lower()


def test_key_not_plain(built):
    key, elf = built["key"], built["elf"]
    assert len(key) == 32
    for needle in (key, key.hex().encode(), key.hex().upper().encode(), key[:12], key[-12:]):
        assert needle not in elf
        assert not any(needle in s for s in _strings(elf))
    assert gen.DECOY.encode() in elf and gen.DECOY != key.hex()
    body = FLAGS.body("key")
    assert_not_plain(built["files"], body)
    for blob in (elf, built["enc"]):
        assert body.encode() not in blob and FLAGS.key.encode() not in blob


def test_key_derivation_runs_in_binary(built):
    """The routine in the template, run on the tables gen baked, gives the AES key;
    the tables sit in the binary's .data, never the key itself."""
    t = gen.tables(FLAGS)
    assert gen.derive(t) == built["key"]
    start, size = _sections(built["elf"])[".data"]
    data = built["elf"][start:start + size]
    assert t.blob() in data
    assert sorted(t.perm) == list(range(32)) and t.perm != list(range(32))


def test_key_backup_decrypts(built):
    enc = built["enc"]
    nonce, body = enc[:12], enc[12:]
    plain = AESGCM(built["key"]).decrypt(nonce, body, None)
    assert len(body) == len(plain) + 16  # ciphertext | 16-byte tag
    text = plain.decode()
    assert text.startswith("-- ")
    assert "CREATE TABLE" in text and "INSERT INTO" in text
    assert text.count(FLAGS.key) == 1
    for wrong in (bytes.fromhex(gen.DECOY), built["key"][::-1], bytes(32)):
        with pytest.raises(InvalidTag):
            AESGCM(wrong).decrypt(nonce, body, None)


def test_key_build_flags():
    src = (Path(gen.__file__).parent / "Dockerfile").read_text()
    assert "SOURCE_DATE_EPOCH" in src
    assert "-ffile-prefix-map" in src
    assert "--build-id=none" in src
    assert re.search(r"FROM --platform=linux/amd64 gcc:[\d.]+@sha256:[0-9a-f]{64}", src)


def test_key_deterministic(tmp_path):
    assert_deterministic("key", tmp_path, FLAGS)
