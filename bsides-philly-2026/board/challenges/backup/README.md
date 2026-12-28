# Backup zip (200 points)

## Board text

> The night before the break-in, Schuylkill Pretzel Works made its usual
> backup of the shared drive, and someone zipped it with a password nobody
> at the bakery can remember. IT swears the password is long and random, so
> do not bother guessing it. The archive does contain a copy of the company
> logo, though, the same one that sits on our public website. Get into the
> archive and read `flag.txt`.
>
> Bring a laptop; you need `bkcrack` (or any known-plaintext attack tool for
> classic ZipCrypto zips). A copy of the logo is attached here. The flag looks like `<prefix>{...}`, for
> example `bsides{...}`, with the text of `flag.txt` exactly as written.

Files given to players: `backup-2026-12-09.zip` (about 9 KB) and
`pretzel-logo.png` (the public logo, about 7 KB).

## Hints

1. (cost 30) This zip uses the old "ZipCrypto" encryption. It has a known
   weakness: if you hold some of the plaintext of one encrypted file, you can
   recover the keys without the password.
2. (cost 60) One file inside is a stored (uncompressed) copy of the logo.
   Give it to `bkcrack` as the known plaintext.

## Walkthrough

1. `bkcrack -L backup-2026-12-09.zip` lists four members; `pretzel-logo.png`
   is `Store` (uncompressed) and encrypted with ZipCrypto.
2. The logo is public, so the plaintext of that member is known:
   `bkcrack -C backup-2026-12-09.zip -c pretzel-logo.png -p pretzel-logo.png`
   prints three internal keys (hex words) in under a minute.
3. Decrypt with the keys, no password needed:
   `bkcrack -C backup-2026-12-09.zip -k <k0> <k1> <k2> -D out.zip`
   (or `-c flag.txt -d flag.deflate` and inflate it). Unzip `out.zip` and read
   `flag.txt`. Brute-forcing the 24-character alphanumeric password is not
   feasible; the keys are all that is needed.

The archive is written by `gen.py` itself (traditional PKWARE encryption with
seeded header bytes) because `zip -P` draws those bytes from the OS RNG, which
would make builds differ run to run. It opens with `unzip`/`zip` normally.
