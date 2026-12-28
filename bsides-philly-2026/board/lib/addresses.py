"""Addresses and offsets the Key and Loyalty walkthroughs quote, for the active flags.

    python -m lib.addresses [event.env]      # builds into a temp dir, prints the numbers

The walkthrough READMEs hold the numbers for event.env.example; after building with
the real flags, compare and update them by hand. Needs Docker (objdump in the pinned images).
"""
from __future__ import annotations

import io
import re
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from lib.config import Flags, load_flags

JNI_SYMBOL = "Java_example_pretzelworks_loyalty_AdminGate_adminToken"


def _sections(elf: bytes) -> dict[str, dict[str, int]]:
    shoff, = struct.unpack_from("<Q", elf, 0x28)
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", elf, 0x3A)
    heads = [struct.unpack_from("<IIQQQQIIQQ", elf, shoff + i * shentsize) for i in range(shnum)]
    names = elf[heads[shstrndx][4]:heads[shstrndx][4] + heads[shstrndx][5]]
    out = {}
    for h in heads:
        name = names[h[0]:names.index(b"\0", h[0])].decode()
        out[name] = {"type": h[1], "addr": h[3], "offset": h[4], "size": h[5], "link": h[6]}
    return out


def _dynsym(elf: bytes, name: str) -> int:
    secs = _sections(elf)
    sym, strtab = secs[".dynsym"], secs[".dynstr"]
    strs = elf[strtab["offset"]:strtab["offset"] + strtab["size"]]
    for i in range(sym["size"] // 24):
        n, _info, _other, _shndx, value, _size = struct.unpack_from(
            "<IBBHQQ", elf, sym["offset"] + i * 24)
        if strs[n:strs.index(b"\0", n)].decode() == name:
            return value
    raise ValueError(f"{name} not exported")


def _disassemble(image: str, tool: str, blob: bytes) -> list[str]:
    run = subprocess.run(
        ["docker", "run", "--rm", "-i", "--platform", "linux/amd64", "--network", "none",
         "--entrypoint", "sh", image, "-c", f"cat > /tmp/b && {tool} /tmp/b"],
        input=blob, capture_output=True, timeout=300)
    if run.returncode != 0:
        raise RuntimeError(f"{tool} failed: {run.stderr.decode(errors='replace')}")
    return run.stdout.decode().splitlines()


def key_addresses(archive: Path, flags: Flags) -> dict[str, int]:
    """Routine, table, buffer, breakpoint (address right after the derive call) and
    the table's file offset, in the pzlock inside key.zip."""
    from challenges.key import gen
    with zipfile.ZipFile(archive) as zf:
        elf = zf.read(gen.IMPLANT, pwd=flags.leak.encode())
    secs = _sections(elf)
    table, buffer = secs[".data"]["addr"], secs[".bss"]["addr"]
    lines = _disassemble(gen.IMAGE, "objdump -d --no-show-raw-insn", elf)
    start = next(i for i, ln in enumerate(lines) if re.search(rf"\$0x{table:x}\b", ln))
    for i in range(start, len(lines)):
        m = re.search(r"\tcall\s+0x([0-9a-f]+)\b", lines[i])
        if m:
            after = re.match(r"\s*([0-9a-f]+):", lines[i + 1]).group(1)
            return {"routine": int(m.group(1), 16), "table": table, "buffer": buffer,
                    "breakpoint": int(after, 16), "table_file_offset": secs[".data"]["offset"]}
    raise ValueError("no call after the table reference")


def loyalty_addresses(apk: Path) -> dict[str, dict[str, int]]:
    """Per ABI: JNI export, helper it calls, .data address of the table, and .data file offset."""
    from challenges.loyalty import gen
    image = gen.builder()
    out: dict[str, dict[str, int]] = {}
    with zipfile.ZipFile(apk) as zf:
        libs = {abi: zf.read(f"lib/{abi}/libloyalty.so") for abi in ("arm64-v8a", "x86_64")}
    for abi, elf in libs.items():
        secs = _sections(elf)
        export = _dynsym(elf, JNI_SYMBOL)
        lines = _disassemble(image, "llvm-objdump -d", elf)
        head = next(i for i, ln in enumerate(lines) if f"<{JNI_SYMBOL}>:" in ln)
        calls = []
        for ln in lines[head + 1:]:
            if not ln.strip():
                break
            m = re.search(r"\b(?:call|callq|bl)\s+0x([0-9a-f]+)\b", ln)
            if m:
                calls.append(int(m.group(1), 16))
        if len(set(calls)) != 1:
            raise ValueError(f"{abi}: expected one direct helper call, saw {calls}")
        out[abi] = {"export": export, "helper": calls[0],
                    "data_address": secs[".data"]["addr"], "data_file_offset": secs[".data"]["offset"]}
    return out


def main(argv: list[str]) -> int:
    from challenges.key import gen as key_gen
    from challenges.loyalty import gen as loyalty_gen
    board = Path(__file__).resolve().parent.parent
    env = Path(argv[0]) if argv else board / "event.env"
    flags = load_flags(env)
    with tempfile.TemporaryDirectory() as tmp:
        key_zip = key_gen.build(flags, Path(tmp) / "key")[0]
        apk = loyalty_gen.build(flags, Path(tmp) / "loyalty")[0]
        key = key_addresses(key_zip, flags)
        loy = loyalty_addresses(apk)
    print(f"# addresses for the flags in {env}")
    print("# key (pzlock, x86-64): README walkthrough step 5")
    for k, v in key.items():
        print(f"key.{k} = 0x{v:x}")
    print("# loyalty (libloyalty.so): README walkthrough steps 2-4")
    for abi, vals in loy.items():
        for k, v in vals.items():
            print(f"loyalty.{abi}.{k} = 0x{v:x}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
