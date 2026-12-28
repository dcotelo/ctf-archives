# The key (400 points, chain step 3)

## Board text

> Just before midnight on Thursday, the same intruder dropped a "locker"
> on the point-of-sale database server at Schuylkill Pretzel Works. Friday
> morning the nightly POS dump was gone and a `backup.enc` sat in its
> place. Incident response pulled the locker binary off the box. It never
> sent the key anywhere: the key is built inside the program itself. Take
> the program apart, rebuild the key, and get the backup back. The flag is
> in the restored dump.
>
> Both files are in `key.zip`. To open it, use `unzip` or 7-Zip; the
> password is your previous flag (the full Leak flag, prefix and braces
> included). Inside are `pzlock`, a 64-bit Linux program, and
> `backup.enc`.
>
> Bring a laptop with any disassembler (Ghidra, free, or `objdump`); `gdb`
> on an x86-64 Linux machine or VM also helps. To decrypt, a few lines of
> Python with the `cryptography` package, or CyberChef. The locker is a
> defanged sample: it touches nothing and only prints a banner, but treat
> it like malware anyway and run it only in a throwaway VM. The flag looks
> like `<prefix>{...}`, for example `bsides{...}`.

File given to players: `key.zip` (ZipCrypto; `pzlock`, a 9 KB static ELF,
deflated, and `backup.enc`, about 53 KB, stored; about 55 KB zipped).

## Hints

1. (cost 60) `backup.enc` is AES-256-GCM laid out as nonce (12 bytes) |
   ciphertext | tag (16 bytes), no associated data; the locker's banner says
   so too. The 32-byte key is never stored: one small function writes it,
   byte by byte, into a 32-byte buffer in `.bss` while reading a 98-byte
   table in `.data`.
2. (cost 100) That function is called from the banner routine right before
   the "fingerprint" line. Either copy its loop into Python and run it over
   the table bytes, or stop the program just after the call (in `gdb`, or
   `qemu-x86_64 -g` with `gdb-multiarch` on a non-x86 machine) and dump the
   32 bytes at the buffer's address.

## Walkthrough

1. `unzip -P '<your Leak flag>' key.zip` (quote it: the braces are shell
   characters), or 7-Zip with the same password. If you want to run
   `pzlock` (in a throwaway VM), `chmod +x pzlock` first.
2. `file pzlock`: a static, stripped x86-64 ELF. `strings pzlock` shows the
   banner, the file format (`nonce[12] | ciphertext | tag[16]`) and a
   `build=<64 hex>` value. That hex is a decoy: it is not the key.
3. Open `pzlock` in Ghidra (defaults, analyze). The entry point is a few
   instructions that call the main routine and exit. The main routine prints
   the banner lines, then calls one function with two addresses: a 98-byte
   table in `.data` and a 32-byte buffer in `.bss`. It then folds the
   buffer into a 16-bit "fingerprint" and prints that, never the key.
4. The function (`derive_key`) loops `i = 0..31` over the table, read as
   `t2[32] | perm[32] | t1[32] | s0 | mul`:

   ```
   s = s0
   for i in 0..31:
       b = t1[perm[i]] ^ t2[i]
       b = rol8(b, (i*3) % 7 + 1)
       b = (b + s) & 0xff
       s = (s * mul + b) & 0xff
       key[i] = b ^ ((i*0x1f + 0x6b) & 0xff)
   ```

   (Ghidra shows the `% 7` as a multiply-by-magic-constant and shift; the
   `0x6b` start and `+0x1f` step sit in a register updated each pass.)
5. Either reimplement that loop in Python over the 98 table bytes (copy them
   from Ghidra's listing of `.data`, or read them at file offset 0x21a0 in
   this build), or dump the key at run time: on x86-64 Linux,
   `gdb ./pzlock`, `break *<address after the call>`, `run`,
   `x/32xb <buffer address>`. On an Apple Silicon Mac, run it in an arm64
   Linux container under `qemu-x86_64 -g 1234 ./pzlock` and attach with
   `gdb-multiarch` (`set architecture i386:x86-64`, `target remote :1234`):
   Docker's x86 emulation does not support ptrace, so plain `gdb` there fails.
   Checked by hand on this build: the routine is at `0x40104c`, the table at
   `0x4031a0`, the buffer at `0x403220`, and a breakpoint at `0x401100`
   (just after the call) dumps the same 32 bytes the reimplementation gives.
6. Decrypt:

   ```python
   from cryptography.hazmat.primitives.ciphers.aead import AESGCM
   enc = open("backup.enc", "rb").read()
   plain = AESGCM(bytes.fromhex("<key hex>")).decrypt(enc[:12], enc[12:], None)
   open("pos-backup.sql", "wb").write(plain)
   ```

   (CyberChef: AES Decrypt, mode GCM, key hex, IV = first 12 bytes, input
   = the bytes in between, GCM tag = last 16 bytes.) A wrong key fails the
   tag check instead of giving garbage.
7. `pos-backup.sql` is a MariaDB dump of the POS database. In the
   `manager_overrides` table one note reads
   `safe code rotated after audit, ref <prefix>{...}`. Submit that flag.

### Build notes (organizers)

`gen.py` renders `implant.c.tmpl` with per-event tables (the AES key is a
hash of the seed and the Leak and Key flags, so new flags give a new key and
a new binary) and compiles it with the pinned image in `Dockerfile`
(`gcc:14.2.0`, linux/amd64 manifest digest `sha256:82549aa8…`), piping the
source in and the ELF out with `--network none`. Docker must be running.
The binary has no libc (`-nostdlib`): its only system calls are `write` to
stdout and `exit`, which `tests/test_key.py` checks in the disassembly, and
it runs under `--network none --read-only --cap-drop ALL`. Byte-identical
across builds: fixed `SOURCE_DATE_EPOCH`, `-ffile-prefix-map`,
`--build-id=none`, stripped at link, and the source reaches the compiler on
stdin so the host path never enters the build. The addresses in step 5 hold
for any flags (the table size and code do not change), but recheck them if
the template changes. Run `make addresses` from `board/` after building
with the event's real flags: it prints the routine, table, buffer and
breakpoint addresses and the table's file offset for that build.
