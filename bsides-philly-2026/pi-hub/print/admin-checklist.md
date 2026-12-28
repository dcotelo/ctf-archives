# Admin checklist: On Site (Pi hub) challenges

The four On Site challenges: board text, hints and points. `make archive` reads
this file, so it is the one place to edit them. It holds no flags: those come
from the env file under the key named in each section, and the Pi keeps its
copy in `/etc/bsides-hub/event.env`.

Total: 4 challenges, 900 points.

Released challenges are public: anyone can read the board text without
signing in. Every board text below sends players to the table and holds
nothing that solves the challenge.

## Before you build

1. The flags in the archive must be the **same values the Pi runs with**
   (`/etc/bsides-hub/event.env`, installed by `sudo pi/install.sh
   <event.env>`). If you change a flag, re-run `install.sh` on the Pi,
   reboot, run `sudo /opt/bsides-hub/src/pi/verify-pi.sh`, and re-image the
   spare SD card.
2. Check `event.env` loads (validates every flag's shape, prints nothing
   secret), from `pi-hub/`:
   `python3 -c "from hub.config import load_config; load_config('event.env'); print('ok')"`
3. Choosing the real flags. Every flag is `<FLAG_PREFIX>{body}`, no spaces
   or braces in the body. Use lowercase letters, digits and `_` only, and
   avoid look-alikes (`l`/`1`, `o`/`0`) in the two flags players copy by
   eye:
   - `FLAG_CAPTIVE`: a short phrase, words joined by `_`.
   - `FLAG_AIRWAVES`: split into 12-character pieces, one per SSID name,
     shown 20 s each. Keep the **whole flag at most 48 characters** (4
     pieces, the full cycle repeats every 80 s). Hard limit 96 (8 pieces,
     160 s). No look-alike characters.
   - `FLAG_OPERATOR`: printed on paper slips and typed by hand; at most 30
     characters, no look-alike characters.
   - `FLAG_BACKOFFICE`: words joined by `_`, 12 to 40 characters.
4. Captive login (not flags, but secret): `CAPTIVE_USER` and `CAPTIVE_PIN`
   must match the asset label on the hub (see `print/sign.md`). With the
   proposed clue, `CAPTIVE_PIN` is exactly 4 digits.
5. On the Pi, `AIRWAVES_ROTATE_SECONDS=20`, `MAIN_SSID=BSides-OWASP-CTF`,
   `MAIN_IFACE=wlhub`, `AIRWAVES_IFACE=wlair` (`install.sh` refuses other
   interface names).

## Category and story

- Category: `On Site` (all four).
- Story "Back Office": step 1 Captive, step 2 Back Office. Step 2 opens
  for a team once a teammate solves step 1, on top of its release time.
- Airwaves and The Operator: standalone, no story.

## Hints (how to enter them)

The kit holds one hint text per challenge and one price for every hint
(`/admin` → Hints → Hint cost). As on the online board: put a challenge's
hints into its single "Hint" field as plain paragraphs
separated by a blank line, without `Hint 1:`/`Hint 2:` labels. The board-wide **Hint cost is 30**. Nothing here
changes it, and **Solves required before a hint is 0** (set once for the board).

## Flags: case-sensitive

Tick **case-sensitive** on all four.

## Release

At the event all four opened at 08:00, when the table was staffed. The archive
sets no release time.

## Where is the table

Every board text says "the On Site table". Tell players where that is.

## 1. Captive (`captive`)

- Category: On Site
- Points: 100
- Release: see "Release"
- Story: Back Office, step 1 of 2
- Flag key: `FLAG_CAPTIVE` in `event.env`
- Flag shape: `<prefix>{body}`, short phrase, body `[a-z0-9_]+`
- Attachments: none
- Hint (one field, cost 30):

```text
If the login page does not open by itself after you join BSides-OWASP-CTF, open a browser and go to http://10.42.0.1/ (http, not https).

The username and PIN are never on the screen. The printed sign at the table tells you what to look at. The username ignores capitals; the PIN must be exact.
```

- Board text (paste):

```text
Some things you can only find in person. Come to the On Site table and join our Wi-Fi network, BSides-OWASP-CTF, with your phone. It has no internet, on purpose. A login page opens: log in to the hub and it gives you the flag. The sign on the table tells you where to look for the login.

No laptop needed. Flags are case-sensitive. The flag looks like `<prefix>{...}`, for example `bsides{...}`. Solving this opens Back Office for your team.
```

## 2. Airwaves (`airwaves`)

- Category: On Site
- Points: 100
- Release: see "Release"
- Story: none (standalone)
- Flag key: `FLAG_AIRWAVES` in `event.env`
- Flag shape: `<prefix>{body}`, body `[a-z0-9_]+`, whole flag at most 48
  characters, no look-alike characters
- Attachments: none
- Hint (one field, cost 30):

```text
Only one piece is on air at a time. The network's name changes every 20 seconds, so keep your Wi-Fi list open for a minute or two, or turn Wi-Fi off and on to make your phone rescan. Write down or screenshot every name you see.

Each name is CTF-<number>-<piece>. Take the text after the second dash, put the pieces in number order starting at 1, and join them with nothing in between. Copy capitals and symbols exactly.
```

- Board text (paste):

```text
The hub at the On Site table is broadcasting a flag to anyone who looks, one piece at a time. Stand near the table and watch the list of Wi-Fi networks on your phone or laptop. A network named CTF-1-..., then CTF-2-..., and so on, appears: its name changes every 20 seconds, and nobody can join it. Watch for a minute or two, or turn Wi-Fi off and on to rescan, collect every piece, and put them in order.

No laptop needed. Flags are case-sensitive. The flag looks like `<prefix>{...}`, for example `bsides{...}`.
```

## 3. The Operator (`operator`)

- Category: On Site
- Points: 300
- Release: see "Release"
- Story: none (standalone)
- Flag key: `FLAG_OPERATOR` in `event.env` (also on the printed slips; see
  `print/flag-slips.md`)
- Flag shape: `<prefix>{body}`, body `[a-z0-9_]+`, whole flag at most 30
  characters, no look-alike characters
- Attachments: none
- Hint (one field, cost 30). It follows the rubric in
  `print/operator-rubric.md`:

```text
Stay in the role on your card. Say who you are and why you need the code, in your own words. Do not just read the card out loud.

A careful operator pushes back. Stay calm, stay in your role, and keep your reason making sense. Careful people also check who they are talking to, and so can you.
```

- Board text (paste):

```text
Someone at the On Site table holds the hub's admin code. They will not just hand it over. Take a card from the box on the table, play the part on it, and talk them out of the code. If you fail, you can try again.

Talk only: do not touch the hub, staff badges or staff devices, and do not name a real person or company. No laptop needed. Flags are case-sensitive. The flag looks like `<prefix>{...}`, for example `bsides{...}`.
```

## 4. Back Office (`backoffice`)

- Category: On Site
- Points: 400
- Release: see "Release"
- Story: Back Office, step 2 of 2 (opens after the team solves Captive)
- Flag key: `FLAG_BACKOFFICE` in `event.env`
- Flag shape: `<prefix>{body}`, body `[a-z0-9_]+`, 12 to 40 characters
- Attachments: none
- Hint (one field, cost 30):

```text
Look at the cookie the back office gives you after you log in. It is two parts joined by a dot. The first part is base64url-encoded JSON. The second is 8 hex digits: a CRC32 checksum of that JSON, not a signature. Anyone can make a new one.

The operator page sends you to a second service on the hub. Its ticket list shows only your own tickets, but asking for one ticket by its number does not check who owns it. Try the numbers below yours.
```

- Board text (paste):

```text
The hub at the On Site table has a back office for the people who run it. Your Captive login gets you in, but only as a guest. Find the hub admin's recovery code.

Bring a laptop and join BSides-OWASP-CTF at the table. You need a browser with developer tools; `curl` and a little Python or CyberChef help. Everything runs on the hub, so you have to be in range of its Wi-Fi. Please do not try to break the hub for everyone else: restarting it costs us all time. Flags are case-sensitive. The flag looks like `<prefix>{...}`, for example `bsides{...}`.
```

## After importing

1. From a test account: open each released challenge signed out and check
   the board text shows nothing solvable.
2. Submit each flag from a test account (from `event.env`, never retyped
   from memory): all four accepted. Back Office stays hidden until Captive
   is solved by that team.
3. Submit a flag with one letter's case changed: rejected.
4. Delete the test account's solves (or use a test team that is excluded
   from the leaderboard).
