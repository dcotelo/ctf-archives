# On Site: the Raspberry Pi hub

Four challenges that need you in the room. A Raspberry Pi runs its own Wi-Fi
with no internet behind it, a login page, and a small back office to break
into. A person plays the operator.

**Spoilers:** everything in this folder gives away the On Site challenges.

- **Captive** (100, phone): get past the hub's login page.
- **Airwaves** (100, phone): read a flag out of Wi-Fi network names.
- **The Operator** (300, talking): talk a staffer out of the admin code.
- **Back Office** (400, laptop): break into the hub's operator site.

## What you need

This is the hardware the event used. Nothing else has been tested.

- Raspberry Pi 4 Model B, using its built-in Wi-Fi for the players' network
- Alfa AWUS036NH USB adapter, for Airwaves
- Official Raspberry Pi 5.1 V / 3 A USB-C supply; a phone charger made it reboot
- Raspberry Pi OS Lite, 64-bit, Trixie (Debian 13)
- Two staff at the table

This published copy was installed on a blank SD card on December 28, 2026
(Raspberry Pi OS Lite image of 2026-12-24). Every check in `verify-pi.sh`
passed, and so did the Wi-Fi, login page and Airwaves on a phone. Still do a
full rehearsal before your event.

## Before you switch it on

- **Ask the venue** before broadcasting your own Wi-Fi networks.
- **Set your country.** It is `US` in both `pi/install.sh` (`COUNTRY`) and
  `hub/render.py` (`COUNTRY`). Change both, and check that channels 36 and 6
  (also in `hub/render.py`) are allowed where you are.
- **The hub is vulnerable on purpose.** Use a dedicated Pi, and never connect
  it to a network you care about while people are playing.

## Install

1. For practice, use `event.2026.env`, which matches the published
   `bsides-philly-2026-full.json`. For a competition, copy `event.env.example`
   to `event.env`, change every value, and build a matching archive with
   `make archive` (see the [event README](../README.md#host-it-for-others)).
   Start from the radio settings in `event.2026.env`.
2. Copy this folder to the Pi. It needs internet for the install only.
3. On the Pi, from this folder:

   ```sh
   sudo pi/install.sh event.2026.env     # or your event.env
   sudo reboot
   sudo /opt/bsides-hub/src/pi/verify-pi.sh
   ```

   The last line must be `all checks passed`.
4. Import the full archive into your CTF box. The Pi never talks to it:
   players type the flags in themselves.

After the install, reach the Pi by Ethernet at `192.168.77.1`. SSH is blocked
on its Wi-Fi.

## Run the table

Everything to print is in `print/`:

- `sign.md`: the table sign, and the label that goes on the hub
- `flag-slips.md`: the slips the operator hands out
- `pretext-cards.md`: the roles players act out
- `operator-rubric.md`: the rules every operator follows
- `runbook.md`: starting up, fixing things and packing up

## Try Back Office without a Pi

From this folder, with Docker:

```sh
export BIND_ADDR=127.0.0.1 WEB_ENV_FILE=../event.2026.env MAINT_ENV_FILE=../event.2026.env
docker build --network host -f backoffice/Dockerfile -t bsides-hub-backoffice:local .
docker compose -f backoffice/compose.yml --env-file event.2026.env up -d
EVENT_ENV=event.2026.env scripts/chain-smoke.sh 127.0.0.1
```

The site is at <http://127.0.0.1:8080>; the login is in `event.2026.env`. The
operator page links to the Pi's address, so use `127.0.0.1:8081` instead. Stop
it with the same `docker compose` command and `down`.
