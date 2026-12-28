# Admin checklist: Schuylkill Pretzel Works breach board

The nine online challenges: board text, hints and points. `make archive` reads
this file, so it is the one place to edit them. It holds no flags: those come
from the env file, under the key named in each section.

Total: 9 challenges, 1,800 points. Event day is Fri 2026-12-11; the incident the
story tells happened Thu 2026-12-10, in `America/New_York` (EST, UTC-5).

## Choosing your own flags

1. `cp event.env.example event.env` (once), then replace every value with a real
   flag. `FLAG_PREFIX` is the kit's flag prefix (`bsides` in the examples) and
   every value must be `<prefix>{body}`. The board texts below show
   `bsides{...}` as the example; if the kit's flag prefix is not `bsides`,
   change it in every pasted board text and in the nine READMEs (and the
   `bsides{...}` assertion in tests/test_board.py).
2. Choosing a real flag. Every body is lowercase `[a-z0-9_]+`: no capitals, no
   spaces, no dashes. Per key:
   - `FLAG_FRONT_DOOR`: exactly 24 lowercase hex characters. Generate it with
     `openssl rand -hex 12`.
   - `FLAG_PATIENT_ZERO`: `tnguyen_<label>_<relay>`. The first token is exactly
     `tnguyen`. `<label>` is one lowercase word, letters only (like `docsview`).
     `<relay>` is a lowercase word plus a number 1..19 (like `mta4`). They must
     match the decoys' style or the real email stands out.
   - `FLAG_TRACKER`: a 16-character body from `[a-z0-9_]`, like the decoy flags.
     Generate it: `LC_ALL=C tr -dc 'a-z0-9_' </dev/urandom | head -c 16`.
   - `FLAG_LOYALTY`: whole flag under 100 characters (it is the app's admin token).
   - `FLAG_LEAK`, `FLAG_KEY`, `FLAG_RECEIPT`, `FLAG_SHIFT`, `FLAG_BACKUP`: short
     phrases of words joined by underscores, 12 to 40 characters.
   - `FLAG_LEAK` and `FLAG_PATIENT_ZERO` are also the zip passwords of The leak and
     The key, and the Patient zero label is the Leak's decode key, so they have
     to be final before you build.
3. `make test` checks the shapes. From the event folder,
   `make archive FLAGS=board/event.env PI_ENV=pi-hub/event.env` then builds and
   solves everything. Docker must be running for Key and Loyalty.
4. `make addresses FLAGS=event.env` prints the addresses and offsets the Key and
   Loyalty walkthroughs quote, in case your flags move them.

## Categories and story

- Categories: `Incident: Pretzel Works` (the three chain steps), `Forensics`,
  `Reversing`, `Crypto`.
- Story "Pretzel Works": step 1 Patient zero, step 2 The leak, step 3 The key.
  Each step opens only after the team solves the one before it, on top of its
  release time.

## Hints (how to enter them)

The kit holds one hint text per challenge and one price for every hint
(`/admin` → Hints → Hint cost). Put all of a
challenge's hints into its single "Hint" field as plain paragraphs separated by
a blank line, with no "Hint 1:"/"Hint 2:" labels (one payment reveals all of it), and set **Hint cost = 30** for the
whole board. The per-hint costs below are the design's relative weights; they
are not entered anywhere. Also set **Solves required before a hint = 0**: drop-in players can buy a hint on their first challenge.

## Flags: case-sensitive

All nine are **case-sensitive**. Every flag body is lowercase, so a
case-insensitive match would also take `BSIDES{...}` variants.

## Waves (`releaseAt`)

How the event released them. The archive sets no release times, so everything
is open from launch; to bring the waves back, set them in `/admin`.

| Wave | America/New_York | UTC | Challenges |
|---|---|---|---|
| 1 | 2026-12-11 08:00 | 2026-12-11 13:00 | Patient zero, Front door, Loyalty app |
| 2 | 2026-12-11 12:00 | 2026-12-11 17:00 | The leak, Receipt printer, Delivery tracker |
| 3 | 2026-12-11 14:00 | 2026-12-11 19:00 | The key, Shift schedule, Backup zip |

## 1. Patient zero (`patient_zero`)

- Category: Incident: Pretzel Works
- Points: 200
- Release: 2026-12-11 08:00 America/New_York (13:00 UTC)
- Story: Pretzel Works, step 1 of 3
- Flag key: `FLAG_PATIENT_ZERO` in `event.env`
- Flag shape: `<prefix>{tnguyen_<label>_<relay>}`: three tokens joined by single underscores. The first is exactly `tnguyen`. `<label>` is one lowercase word, letters only (like `docsview`). `<relay>` is a lowercase word plus a number 1..19 (like `mta4`). Both must be absent from the decoy lists in `challenges/patient_zero/gen.py`. `make test` rejects a malformed value.
- Attachments (upload these, byte for byte): `dist/patient_zero/phish.zip`
- Hint 1: cost 30. Every lure has a `Message-ID`. The mail log shows which ones were delivered; the proxy log shows which links were clicked. Only one qualifies.
- Hint 2: cost 40. The recipient is stripped from the emails, so the victim comes from the logs, not the `.eml`. The relay is in the topmost `Received:`.
- Board text (paste):

```text
Schuylkill Pretzel Works has been breached, and every investigation starts with one question: how did they get in? Somebody in accounts payable opened a phishing email, and the mail gateway and the web proxy both kept their logs. Our mail archive holds two dozen lure emails that all look equally believable. Only one of them was delivered to a person who then clicked it.

Find that email and give us three facts, joined by underscores: the user who was the victim, the first label of the payload domain in the email's link, and the first label of the relay host that handed the message to our gateway.

Bring a laptop; you need `grep` and a text editor or email client that can open `.eml` files. The flag looks like `<prefix>{victim_payloaddomainlabel_relayhost}`, for example `bsides{...}`. The victim is a login name such as `jdoe`, the payload domain label is the part before the first dot of `label.example-site.example`, and the relay host is the first label of the relay's name on the outer `Received:` line, such as `relay01` in `relay01.sender.example`. All three are lowercase letters and digits.
```

## 2. Front door (`front_door`)

- Category: Forensics
- Points: 100
- Release: 2026-12-11 08:00 America/New_York (13:00 UTC)
- Story: none (standalone)
- Flag key: `FLAG_FRONT_DOOR` in `event.env`
- Flag shape: `<prefix>{body}` with body exactly 24 lowercase hex characters, the same shape as the 1000+ decoy session ids. Generate it: `openssl rand -hex 12`.
- Attachments (upload these, byte for byte): `dist/front_door/auth.log.gz`
- Hint 1: cost 20. Attackers who guess passwords fail a lot before they succeed. Look for a source address whose run of failures ends in a success; the noisiest address is not always the one that got in.
- Board text (paste):

```text
Schuylkill Pretzel Works noticed something wrong on Thursday afternoon: the accounts-payable clerk's login was used from somewhere it should not have been. The VPN gateway keeps a full day of authentication logs. Somebody hammered the front door until it opened. Find the one login that let them in and give us the session id it was handed.

Bring a laptop; you need `grep` or `zgrep` (or any tool that reads gzip). The flag looks like `<prefix>{<session id>}`, for example `bsides{...}` with the session id from the log between the braces.
```

## 3. Loyalty app (`loyalty`)

- Category: Reversing
- Points: 200
- Release: 2026-12-11 08:00 America/New_York (13:00 UTC)
- Story: none (standalone)
- Flag key: `FLAG_LOYALTY` in `event.env`
- Flag shape: `<prefix>{body}`, body `[a-z0-9_]+`, keep the whole flag under 100 characters (the generator refuses more than 120). It is the admin token, so make it look like one: words joined by underscores, about 20 to 40 characters.
- Attachments (upload these, byte for byte): `dist/loyalty/pretzel-points.apk`
- Hint 1: cost 30. The customer screen is a dead end. Look at the class that talks about admin routes: it hands one route string to a `native` method. That method's body is the exported function with the long `Java_..._adminToken` name in `lib/x86_64/libloyalty.so` (or the arm64 copy; same logic).
- Hint 2: cost 50. The native function gets the route's characters, passes them and one table in `.data` to a helper, and returns what the helper wrote as a Java string. The table is `t2[n] | perm[n] | t1[n] | s0 | mul`, where `n` is the token length and `perm` is a shuffle of `0..n-1`. Copy the helper's loop into Python and feed it the route as bytes.
- Board text (paste):

```text
Thursday night someone granted a brand-new Pretzel Points account 50,000 points, enough free pretzels for a year. The request hit a staff-only route on the loyalty service and carried a valid admin token. Keisha Dawson, who runs the loyalty program at Schuylkill Pretzel Works, says no one on staff ever typed a token: the store tablets run the same Pretzel Points app as customers, and the token is built into it. Here is that app. Find the token it sends.

The file is `pretzel-points.apk`, an Android app. You do not need a phone. Bring a laptop with a decompiler such as jadx (free) for the app's code, and any disassembler (Ghidra, free, or even `objdump`) for the part that isn't Java. The app is a defanged copy: it asks for no permissions and has no network code. The admin token is the flag. It looks like `<prefix>{...}`, for example `bsides{...}`.
```

## 4. The leak (`leak`)

- Category: Incident: Pretzel Works
- Points: 300
- Release: 2026-12-11 12:00 America/New_York (17:00 UTC)
- Story: Pretzel Works, step 2 of 3
- Flag key: `FLAG_LEAK` in `event.env`
- Flag shape: `<prefix>{body}`, body `[a-z0-9_]+`, words joined by underscores, about 12 to 40 characters. Also the zip password for The key, so avoid anything odd.
- Attachments (upload these, byte for byte): `dist/leak/leak.zip`
- Hint 1: cost 45. Show only queries (`dns.flags.response == 0`) and look for a zone whose first labels are long and random. The DNS transaction ID counts up; some queries were sent twice.
- Hint 2: cost 75. Two zones look like exfiltration and only one decodes. The labels are base32; the bytes underneath are XORed with the payload domain label, the middle token of your Patient zero flag.
- Board text (paste):

```text
Thursday evening, the same day the phish was clicked, the accounts-payable workstation at Schuylkill Pretzel Works started talking to the internet in a very strange way. Our DNS resolver kept a packet capture of every query on the office network from 19:30 to 20:45 ET. We think the customer list walked out the door one lookup at a time. Work out what left, put it back together, and find the flag inside it.

The capture is in `leak.zip`. To open it, use `unzip` or 7-Zip; the password is your previous flag (the full Patient zero flag, prefix and braces included). Inside is a `.pcapng` file.

Bring a laptop with Wireshark or `tshark`, plus something that can do base32 and XOR (CyberChef or a few lines of Python). The intruder's tooling came from the same payload you traced in Patient zero. The flag looks like `<prefix>{...}`, for example `bsides{...}`.
```

## 5. Receipt printer (`receipt`)

- Category: Forensics
- Points: 100
- Release: 2026-12-11 12:00 America/New_York (17:00 UTC)
- Story: none (standalone)
- Flag key: `FLAG_RECEIPT` in `event.env`
- Flag shape: `<prefix>{body}`, body `[a-z0-9_]+`, a short phrase joined by underscores; it is printed on a receipt 42 characters per line; keep the whole flag at most 42 characters so it prints on one line.
- Attachments (upload these, byte for byte): `dist/receipt/print.bin`
- Hint 1: cost 15. The file is ESC/POS: `ESC` (0x1b) and `GS` (0x1d) commands mixed with printable text. The printer ignores the commands and prints the rest.
- Hint 2: cost 25. Receipts end with a paper cut, `GS V`. Render each one and look for the receipt that is not an order.
- Board text (paste):

```text
The counter printer at Schuylkill Pretzel Works spat out something strange during Thursday night's rush. Our POS vendor dumped the printer's raw byte stream for the whole night: hundreds of order receipts, and one that is not an order. Find it and read us what it says.

Bring a laptop; you need a way to read ESC/POS printer data: a small script of your own (the format is simple), or any ESC/POS viewer or emulator that accepts a raw byte stream. `strings` will not be enough. The flag looks like `<prefix>{<text>}`, for example `bsides{...}`, with the text printed on that receipt between the braces (lowercase letters, digits and underscores).
```

## 6. Delivery tracker (`tracker`)

- Category: Forensics
- Points: 200
- Release: 2026-12-11 12:00 America/New_York (17:00 UTC)
- Story: none (standalone)
- Flag key: `FLAG_TRACKER` in `event.env`
- Flag shape: `<prefix>{body}`, body exactly 16 characters from `[a-z0-9_]`, like the decoy flags in the other rotation commits. Generate it: `LC_ALL=C tr -dc 'a-z0-9_' </dev/urandom | head -c 16`.
- Attachments (upload these, byte for byte): `dist/tracker/tracker.tar.gz`
- Hint 1: cost 30. Look for commits that no branch can reach. `git fsck` can list them, but you have to tell it not to trust the reflog.
- Hint 2: cost 50. Many keys in the history look right and are not. The repository's own `src/keys.py` says which one is real: the last two hex digits are a checksum of the rest.
- Board text (paste):

```text
The delivery vans at Schuylkill Pretzel Works are dispatched from a small tracker repository: route manifests, gateway settings, the lot. Someone pasted a live gateway key into it, and the team rotated keys again and again to cover their tracks. A year of cleanup later, the one key that was actually live is still somewhere in that repository, but nobody can point to it from the history anyone looks at. Recover the flag from the commit that recorded the real rotation.

Bring a laptop; you need `git` (the real command-line tool, version 2.x). The flag looks like `<prefix>{<body>}`, for example `bsides{...}`.
```

## 7. The key (`key`)

- Category: Incident: Pretzel Works
- Points: 400
- Release: 2026-12-11 14:00 America/New_York (19:00 UTC)
- Story: Pretzel Works, step 3 of 3
- Flag key: `FLAG_KEY` in `event.env`
- Flag shape: `<prefix>{body}`, body `[a-z0-9_]+`, about 12 to 40 characters.
- Attachments (upload these, byte for byte): `dist/key/key.zip`
- Hint 1: cost 60. `backup.enc` is AES-256-GCM laid out as nonce (12 bytes) | ciphertext | tag (16 bytes), no associated data; the locker's banner says so too. The 32-byte key is never stored: one small function writes it, byte by byte, into a 32-byte buffer in `.bss` while reading a 98-byte table in `.data`.
- Hint 2: cost 100. That function is called from the banner routine right before the "fingerprint" line. Either copy its loop into Python and run it over the table bytes, or stop the program just after the call (in `gdb`, or `qemu-x86_64 -g` with `gdb-multiarch` on a non-x86 machine) and dump the 32 bytes at the buffer's address.
- Board text (paste):

```text
Just before midnight on Thursday, the same intruder dropped a "locker" on the point-of-sale database server at Schuylkill Pretzel Works. Friday morning the nightly POS dump was gone and a `backup.enc` sat in its place. Incident response pulled the locker binary off the box. It never sent the key anywhere: the key is built inside the program itself. Take the program apart, rebuild the key, and get the backup back. The flag is in the restored dump.

Both files are in `key.zip`. To open it, use `unzip` or 7-Zip; the password is your previous flag (the full Leak flag, prefix and braces included). Inside are `pzlock`, a 64-bit Linux program, and `backup.enc`.

Bring a laptop with any disassembler (Ghidra, free, or `objdump`); `gdb` on an x86-64 Linux machine or VM also helps. To decrypt, a few lines of Python with the `cryptography` package, or CyberChef. The locker is a defanged sample: it touches nothing and only prints a banner, but treat it like malware anyway and run it only in a throwaway VM. The flag looks like `<prefix>{...}`, for example `bsides{...}`.
```

## 8. Shift schedule (`shift`)

- Category: Forensics
- Points: 100
- Release: 2026-12-11 14:00 America/New_York (19:00 UTC)
- Story: none (standalone)
- Flag key: `FLAG_SHIFT` in `event.env`
- Flag shape: `<prefix>{body}`, body `[a-z0-9_]+`, a few words and digits joined by underscores (an audit token).
- Attachments (upload these, byte for byte): `dist/shift/schedule.xlsx`
- Hint 1: cost 15. A sheet can be hidden in two ways. Right-click "Unhide" only lists one of them; the other is set in the sheet's properties, or in the workbook's XML.
- Board text (paste):

```text
The Schuylkill Pretzel Works rota for the week of the breach. HR keeps it in one spreadsheet, and the accounts-payable clerk was on the clock when her login was abused. Whoever built this file left something in it that the normal menus will not show you. Find the audit token.

Bring a laptop; you need Excel (with its VBA editor) or `unzip` and a text editor. The flag looks like `<prefix>{<words and digits>}`, for example `bsides{...}` with the token between the braces.
```

## 9. Backup zip (`backup`)

- Category: Crypto
- Points: 200
- Release: 2026-12-11 14:00 America/New_York (19:00 UTC)
- Story: none (standalone)
- Flag key: `FLAG_BACKUP` in `event.env`
- Flag shape: `<prefix>{body}`, body `[a-z0-9_]+`, about 12 to 40 characters.
- Attachments (upload these, byte for byte): `dist/backup/backup-2026-12-09.zip`, `dist/backup/pretzel-logo.png`
- Hint 1: cost 30. This zip uses the old "ZipCrypto" encryption. It has a known weakness: if you hold some of the plaintext of one encrypted file, you can recover the keys without the password.
- Hint 2: cost 60. One file inside is a stored (uncompressed) copy of the logo. Give it to `bkcrack` as the known plaintext.
- Board text (paste):

```text
The night before the break-in, Schuylkill Pretzel Works made its usual backup of the shared drive, and someone zipped it with a password nobody at the bakery can remember. IT swears the password is long and random, so do not bother guessing it. The archive does contain a copy of the company logo, though, the same one that sits on our public website. Get into the archive and read `flag.txt`.

Bring a laptop; you need `bkcrack` (or any known-plaintext attack tool for classic ZipCrypto zips). A copy of the logo is attached here. The flag looks like `<prefix>{...}`, for example `bsides{...}`, with the text of `flag.txt` exactly as written.
```
