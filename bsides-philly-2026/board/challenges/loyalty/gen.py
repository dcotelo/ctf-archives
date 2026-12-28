"""Loyalty app (200): the inert "Pretzel Points" Android APK.

The Java side (app/src) shows one points screen and carries a staff class,
AdminGate, that names the admin route and declares `native String
adminToken(String route)`. libloyalty.so (app/jni/loyalty.c.tmpl, arm64-v8a
and x86_64) computes the token: derive_token() hashes the route into a state
byte, then unscrambles a per-event table in .data under a keystream that the
route keeps driving, byte by byte. The token is the
loyalty flag and sits in no file, only in what that routine returns for
AdminGate.ADMIN_PATH.

Built without Gradle in the digest-pinned image in Dockerfile: one container
run makes the .so files, classes.dex and aapt2's manifest + resources.arsc;
this module zips them with fixed timestamps; a second run zipaligns and signs
(APK Signature Scheme v2 only, RSA PKCS#1 v1.5, so the signature is
deterministic) with a throwaway key derived from the seed. No keystore is
committed.
"""
from __future__ import annotations

import hashlib
import io
import random
import re
import subprocess
import tarfile
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from math import gcd
from pathlib import Path
from string import Template

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from lib.canon import COMPANY, SEED
from lib.config import Flags

APK = "pretzel-points.apk"
PACKAGE = "example.pretzelworks.loyalty"
HERE = Path(__file__).parent
APP = HERE / "app"
DOCKERFILE = HERE / "Dockerfile"
TEMPLATE = APP / "jni" / "loyalty.c.tmpl"
ZIP_TIME = (2026, 11, 20, 9, 30, 0)
MAX_TOKEN = 120

_JAVA = APP / "src" / "example" / "pretzelworks" / "loyalty"


def _const(java: str, name: str) -> str:
    return re.search(rf'static final String {name} = "([^"]+)";', java).group(1)


_ADMIN_JAVA = (_JAVA / "AdminGate.java").read_text()
ADMIN_PATH = _const(_ADMIN_JAVA, "ADMIN_PATH")
TOKEN_HEADER = _const(_ADMIN_JAVA, "TOKEN_HEADER")
PUBLIC_PATHS = re.findall(r'static final String \w+ = "(/api/[^"]+)";',
                          (_JAVA / "LoyaltyApi.java").read_text())


def token(flags: Flags) -> str:
    """The admin token is the full loyalty flag."""
    return flags.loyalty


@dataclass(frozen=True)
class Tables:
    t2: list[int]
    perm: list[int]
    t1: list[int]
    s0: int
    mul: int

    def blob(self) -> bytes:
        """The table as the library stores it (struct gate_tab, no padding)."""
        return bytes(self.t2 + self.perm + self.t1 + [self.s0, self.mul])


def _rol(v: int, r: int) -> int:
    return ((v << r) | (v >> (8 - r))) & 0xFF


def _ror(v: int, r: int) -> int:
    return ((v >> r) | (v << (8 - r))) & 0xFF


def _route_state(t: Tables, route: str) -> int:
    s = t.s0
    for c in route.encode():
        s = (s * t.mul + c) & 0xFF
    return s


def derive(t: Tables, route: str) -> bytes:
    """derive_token() from loyalty.c.tmpl, line for line."""
    r = route.encode()
    if not r:
        return b""
    s, out = _route_state(t, route), bytearray()
    for i in range(len(t.perm)):
        x = _ror(t.t1[t.perm[i]] ^ t.t2[i], (i * 5) % 7 + 1)
        x ^= s
        s = (s * t.mul + r[i % len(r)]) & 0xFF
        out.append((x + i * 0x2D + 0x51) & 0xFF)
    return bytes(out)


def tables(flags: Flags, seed: int = SEED) -> Tables:
    """Random t2/perm/s0/mul from the seed, then t1 solved so derive(ADMIN_PATH) == token."""
    tok = token(flags).encode()
    if len(tok) > MAX_TOKEN:
        raise ValueError(f"loyalty: flag longer than {MAX_TOKEN} bytes")
    n = len(tok)
    rng = random.Random(f"loyalty-tables-{seed}")
    t2 = list(rng.randbytes(n))
    perm = list(range(n))
    while perm == list(range(n)):
        rng.shuffle(perm)
    s0, mul = rng.randrange(256), rng.randrange(3, 256, 2)
    t1 = [0] * n
    probe = Tables(t2, perm, t1, s0, mul)
    s, route = _route_state(probe, ADMIN_PATH), ADMIN_PATH.encode()
    for i in range(n):
        x = (tok[i] - i * 0x2D - 0x51) & 0xFF
        t1[perm[i]] = _rol(x ^ s, (i * 5) % 7 + 1) ^ t2[i]
        s = (s * mul + route[i % len(route)]) & 0xFF
    t = Tables(t2, perm, t1, s0, mul)
    if derive(t, ADMIN_PATH) != tok:
        raise AssertionError("loyalty: table inversion does not round-trip")
    return t


def _c_array(values: list[int]) -> str:
    return "{" + ", ".join(f"0x{v:02x}" for v in values) + "}"


def source(flags: Flags, seed: int = SEED) -> str:
    t = tables(flags, seed)
    tab = (f"{{\n    {_c_array(t.t2)},\n    {_c_array(t.perm)},\n    {_c_array(t.t1)},\n"
           f"    0x{t.s0:02x}, 0x{t.mul:02x},\n}}")
    return Template(TEMPLATE.read_text()).substitute(N=len(t.perm), TAB=tab)


# --- throwaway signing key, derived from the seed ---------------------------------

def _probable_prime(n: int, rng: random.Random) -> bool:
    for p in (3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47):
        if n % p == 0:
            return n == p
    d, r = n - 1, 0
    while d % 2 == 0:
        d, r = d // 2, r + 1
    for _ in range(40):
        x = pow(rng.randrange(2, n - 1), d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def _prime(rng: random.Random, bits: int, e: int) -> int:
    while True:
        c = rng.getrandbits(bits) | (3 << (bits - 2)) | 1
        if gcd(e, c - 1) == 1 and _probable_prime(c, rng):
            return c


def signing_material(seed: int = SEED) -> tuple[bytes, bytes]:
    """(PKCS#8 DER private key, DER certificate): RSA-2048 from seeded primes and a
    self-signed cert with fixed fields, so every build signs with the same key."""
    rng = random.Random(f"loyalty-signing-{seed}")
    e = 65537
    p = _prime(rng, 1024, e)
    q = _prime(rng, 1024, e)
    while q == p:
        q = _prime(rng, 1024, e)
    n, phi = p * q, (p - 1) * (q - 1)
    d = pow(e, -1, phi)
    key = rsa.RSAPrivateNumbers(p, q, d, rsa.rsa_crt_dmp1(d, p), rsa.rsa_crt_dmq1(d, q),
                                rsa.rsa_crt_iqmp(p, q),
                                rsa.RSAPublicNumbers(e, n)).private_key()
    name = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Pennsylvania"),
        x509.NameAttribute(NameOID.LOCALITY_NAME, "Philadelphia"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, COMPANY),
        x509.NameAttribute(NameOID.COMMON_NAME, "Pretzel Works Mobile"),
    ])
    cert = (x509.CertificateBuilder()
            .subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(rng.getrandbits(63) | 1)
            .not_valid_before(datetime(2026, 1, 15, tzinfo=timezone.utc))
            .not_valid_after(datetime(2056, 1, 15, tzinfo=timezone.utc))
            .sign(key, hashes.SHA256()))
    pk8 = key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                            serialization.NoEncryption())
    return pk8, cert.public_bytes(serialization.Encoding.DER)


# --- container plumbing ------------------------------------------------------------

def builder() -> str:
    """Build (once, cached by Dockerfile hash) the builder image from the Dockerfile alone."""
    text = DOCKERFILE.read_bytes()
    tag = f"board-loyalty-builder:{hashlib.sha256(text).hexdigest()[:12]}"
    have = subprocess.run(["docker", "image", "inspect", tag], capture_output=True)
    if have.returncode != 0:
        subprocess.run(["docker", "build", "--platform", "linux/amd64", "-q", "-t", tag, "-"],
                       input=text, check=True, capture_output=True)
    return tag


def _tar(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as tf:
        for name in sorted(files):
            info = tarfile.TarInfo(name)
            info.size, info.mtime, info.mode = len(files[name]), 0, 0o644
            tf.addfile(info, io.BytesIO(files[name]))
    return buf.getvalue()


def _untar(data: bytes) -> dict[str, bytes]:
    with tarfile.open(fileobj=io.BytesIO(data)) as tf:
        return {m.name.removeprefix("./"): tf.extractfile(m).read()
                for m in tf.getmembers() if m.isfile()}


def _run(mode: str, files: dict[str, bytes]) -> bytes:
    run = subprocess.run(["docker", "run", "--rm", "-i", "--platform", "linux/amd64",
                          "--network", "none", builder(), "sh", "-c",
                          f"tar -x && sh build.sh {mode}"],
                         input=_tar(files), capture_output=True, timeout=900)
    if run.returncode != 0 or not run.stdout:
        raise RuntimeError(f"loyalty: {mode} step failed: {run.stderr.decode(errors='replace')}")
    return run.stdout


def _app_files(flags: Flags, seed: int) -> dict[str, bytes]:
    files = {p.relative_to(APP).as_posix(): p.read_bytes()
             for p in sorted(APP.rglob("*")) if p.is_file() and p != TEMPLATE}
    files["jni/loyalty.c"] = source(flags, seed).encode()
    return files


def assemble(parts: dict[str, bytes]) -> bytes:
    """The unsigned APK: aapt2's entries, classes.dex, then the native libraries."""
    with zipfile.ZipFile(io.BytesIO(parts["base.apk"])) as zf:
        base = [(i.filename, zf.read(i)) for i in zf.infolist()]
    manifest = [e for e in base if e[0] == "AndroidManifest.xml"]
    rest = [e for e in base if e[0] != "AndroidManifest.xml"]
    entries = manifest + [("classes.dex", parts["classes.dex"])] + rest
    entries += [(f"lib/{abi}/libloyalty.so", parts[f"lib/{abi}/libloyalty.so"])
                for abi in ("arm64-v8a", "x86_64")]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as out:
        for name, data in entries:
            info = zipfile.ZipInfo(name, ZIP_TIME)
            info.create_system = 0
            info.external_attr = 0
            # resources.arsc must stay uncompressed (and aligned) for targetSdk 30+.
            info.compress_type = zipfile.ZIP_STORED if name == "resources.arsc" else zipfile.ZIP_DEFLATED
            out.writestr(info, data, compresslevel=9)
    return buf.getvalue()


def build(flags: Flags, out: Path, seed: int = SEED) -> list[Path]:
    parts = _untar(_run("build", _app_files(flags, seed)))
    pk8, cert = signing_material(seed)
    apk = _run("sign", {"build.sh": (APP / "build.sh").read_bytes(),
                        "unsigned.apk": assemble(parts), "key.pk8": pk8, "cert.der": cert})
    if not apk.startswith(b"PK\x03\x04"):
        raise RuntimeError("loyalty: signing step did not return an APK")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / APK
    path.write_bytes(apk)
    return [path]
