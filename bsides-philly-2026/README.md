# BSides Philly 2026 CTF

Schuylkill Pretzel Works, a (fictional) Philly bakery, has been breached. You
are the incident response team. This is the Jeopardy board from the CTF run at
the OWASP Village at BSides Philly on December 11, 2026.

![The board after import: the three-step Pretzel Works story, then Forensics, Reversing and Crypto challenges](images/board.png)

| Challenge | Category | Points |
|---|---|---:|
| Patient zero | Incident: Pretzel Works, step 1 | 200 |
| The leak | Incident: Pretzel Works, step 2 | 300 |
| The key | Incident: Pretzel Works, step 3 | 400 |
| Front door | Forensics | 100 |
| Receipt printer | Forensics | 100 |
| Shift schedule | Forensics | 100 |
| Delivery tracker | Forensics | 200 |
| Loyalty app | Reversing | 200 |
| Backup zip | Crypto | 200 |
| Captive | On Site | 100 |
| Airwaves | On Site | 100 |
| The Operator | On Site | 300 |
| Back Office | On Site | 400 |

There are two archives on the
[release page](https://github.com/dcotelo/ctf-archives/releases/tag/bsides-philly-2026-v1):

- **`bsides-philly-2026-online.json`**: the nine online challenges, 1,800
  points. All you need is a laptop. **Start here.**
- **`bsides-philly-2026-full.json`**: all 13, 2,700 points. The four On Site
  challenges cannot be solved without the [Raspberry Pi hub](pi-hub/) and
  someone to staff its table.

The event also ran the kit's Secure Development module. That is not in the
archive; the [kit's docs](https://owasp.github.io/owasp-ctf-in-a-box/) explain
how to run it.

## Spoilers

The archive is plain text and **holds every flag**. If you are playing, import
it without opening it, and stay out of `board/`, `pi-hub/` and
`flags.2026.env`. The admin pages show flags too.

## Play it on your own machine

You need Docker with Compose v2, `openssl`, and ports 80 and 443 free.

1. Start a fresh kit:

   ```sh
   git clone -b v2.1.0 https://github.com/OWASP/owasp-ctf-in-a-box
   cd owasp-ctf-in-a-box
   ./scripts/dev-stack up
   ```

   The first start builds everything and takes a few minutes. It prints an
   **admin claim code** once, so copy it.
2. Open <http://localhost/sign-in> and create an account.
3. Open <http://localhost/admin/claim> and enter the claim code.
4. Go to **Admin → Event** and turn on **Freeze scoring**. The demo event is
   live, and the kit refuses to import into a live event.
5. On the same page, open **Event archive — export / import**, choose
   `bsides-philly-2026-online.json`, and click **Import bundle**.

   > **Importing replaces everything on that box**: challenges, teams, solves
   > and scores. Never do it on a box you care about.

   Confirm twice; the second time, type `REPLACE EVERYTHING`. You should see
   "Imported — Jeopardy: 9 created, 0 updated."
6. Turn **Freeze scoring** off, then click **Launch now**. You need both:
   importing leaves the event frozen and not launched.
7. In your profile, create a team or pick **Play solo**, then open **Flags**.

One account is enough to play alone. When you are done,
`./scripts/dev-stack down --wipe` removes the kit and its data.

### Tools you will want

`grep`, `git`, Python 3, a spreadsheet app or `unzip`, Wireshark or `tshark`,
[jadx](https://github.com/skylot/jadx),
[Ghidra](https://github.com/NationalSecurityAgency/ghidra) or `objdump`, and
[bkcrack](https://github.com/kimci86/bkcrack). Each challenge says what it
needs. The binary and the Android app are harmless: they were written for this
event and do nothing but print or display text.

## Host it for others

Set up a real box with the
[kit's hosting guide](https://owasp.github.io/owasp-ctf-in-a-box/), not
`dev-stack`. Then import as in steps 4 to 6 above.

**For a competition, build your own flags.** The published ones are public.
You need Python 3.12 or newer, Docker, `git` and `zip`:

```sh
cp board/event.env.example board/event.env      # then replace every flag
cp pi-hub/event.env.example pi-hub/event.env    # then replace every value
make archive FLAGS=board/event.env PI_ENV=pi-hub/event.env
```

This regenerates every file, checks that each online challenge can still be
solved, and writes both archives to `dist/`. Both env files are needed even if
you only use the online archive, and must share the same `FLAG_PREFIX`.
[board/admin-checklist.md](board/admin-checklist.md) lists the rules for each
flag. The walkthroughs stay public, so expect players to find the methods.

At the event the board opened in three waves. The archive opens everything at
launch. To bring the waves back, set release times in `/admin`:

- **08:00:** Patient zero, Front door, Loyalty app, and all of On Site
- **12:00:** The leak, Receipt printer, Delivery tracker
- **14:00:** The key, Shift schedule, Backup zip

## What is in this folder

- `board/`: a generator, solver and walkthrough for each online challenge
- `pi-hub/`: the Raspberry Pi hub and everything to print for its table
- `flags.2026.env`: the original online flags
- `make test` runs every test. It also needs `bkcrack` and `tshark`, and
  `qemu-user-static` on an Intel or AMD Linux machine.
