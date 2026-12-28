# Staff runbook: On Site table (Pi hub)

No flags or passwords here. Print 2 copies; keep one
at the table, one in the spares bag.

Written for a one-day conference table; adjust the times to your event.
2+ staff at the table at all times.

## What runs where

| Thing | Where | Players use it as |
|---|---|---|
| Players' Wi-Fi `BSides-OWASP-CTF` | Pi built-in radio (`wlhub`), open, 5 GHz, no internet | Join it |
| Captive portal | `http://10.42.0.1/` (port 80) | Login page |
| Back Office web | `http://10.42.0.1:8080` | Laptop, deep challenge |
| Back Office maintenance API | `http://10.42.0.1:8081` | Laptop, deep challenge |
| Airwaves | USB Alfa adapter (`wlair`), 2.4 GHz, locked, **one name on air at a time, changes every 20 s** (`CTF-1-...`, `CTF-2-...`, ...) | Read the Wi-Fi list |
| The Operator | A staffer + flag slips | Talk |

Staff access is **only** by Ethernet cable to the Pi: the Pi's `eth0` is
`192.168.77.1/24`. SSH is blocked on the Wi-Fi side.

## Power

**Official Raspberry Pi 5.1 V / 3 A USB-C supply only.** A phone charger
caused an under-voltage reboot once. The spare supply in the bag is the
same model.

Check for power trouble at any time:

```sh
vcgencmd get_throttled     # 0x0 = fine; anything else = swap the supply
```

## Connect a staff laptop

1. Cable the laptop to the Pi's Ethernet port.
2. Give the laptop's wired port a fixed address: `192.168.77.2`, mask
   `255.255.255.0`, no gateway.
3. `ssh hub@192.168.77.1`
4. On event day `sudo` asks for the `hub` password. The hub's owner
   hands it to the table lead; it is not written here.

## Boot

1. Plug in the official supply. Wait about 2 minutes.
2. Everything starts on its own: Wi-Fi, portal, Back Office, Airwaves.
3. Connect the staff laptop and run:

   ```sh
   sudo /opt/bsides-hub/src/pi/verify-pi.sh --event
   ```

   It takes about 30 seconds (it watches the Airwaves name change). It
   must end with `all checks passed`. Any `FAIL:` line: see "Fixes" below.
   It never prints a flag.
4. Phone check: join `BSides-OWASP-CTF`, the login page opens. Watch the
   Wi-Fi list for a minute: the `CTF-<n>-...` name changes every 20 s.

## Shut down

```sh
sudo poweroff
```

Wait until the green light stops blinking (about 20 s), then unplug.
Never pull the power while it is running unless it is frozen.

## Fixes

Start with the status of everything:

```sh
systemctl status 'bsides-*' --no-pager
```

| Symptom | Do this |
|---|---|
| Nobody sees `BSides-OWASP-CTF`, or phones join but get no address | `sudo systemctl restart bsides-hostapd@wlhub bsides-dnsmasq` |
| Login page does not load | `sudo systemctl restart bsides-portal`. Tell the player to open `http://10.42.0.1/` (http, not https). |
| Airwaves name stopped changing or is gone | `sudo systemctl restart bsides-hostapd@wlair bsides-airwaves-rotate`. Check the Alfa adapter's USB cable. |
| Back Office web (:8080) broken or slow | see "Restart a container" |
| Back Office API (:8081) broken or slow | see "Restart a container" |
| Everything is weird | `sudo reboot`, wait 2 min, run `verify-pi.sh --event` |
| Pi keeps rebooting | Power. Run `vcgencmd get_throttled`; swap to the spare supply. |

Do not run `iw dev wlair info` where players can see the screen: it shows
the current Airwaves piece.

### Restart a container

```sh
cd /opt/bsides-hub/src
sudo docker compose -f backoffice/compose.yml --env-file /etc/bsides-hub/event.env ps
sudo docker compose -f backoffice/compose.yml --env-file /etc/bsides-hub/event.env restart web    # :8080
sudo docker compose -f backoffice/compose.yml --env-file /etc/bsides-hub/event.env restart maint  # :8081
```

Both are read-only and keep nothing in memory that matters: a restart loses
nothing. Restarting both at once: `sudo systemctl restart bsides-backoffice`.

## Swap the SD card

The spare card holds the same image, made after the final `install.sh`. If
`event.env` changed after the image was made, the spare has old flags:
re-image it before the event, not on the day.

1. `sudo poweroff`, wait, unplug.
2. Swap the card (slot on the underside).
3. Plug in, wait 2 min, run `verify-pi.sh --event`.
4. Keep the old card so the hub's owner can look at it later.

## Swap the power supply

1. Unplug the old supply (do `sudo poweroff` first if the Pi still runs).
2. Plug in the spare official supply.
3. Wait 2 min, run `verify-pi.sh --event`.

## If the Pi board dies

- **The Operator keeps going.** It needs no Pi.
- **Captive and Airwaves are gone** for the day. Tell players who ask.
- **Back Office**: can run on the staff laptop with the same containers.
  Read the warnings first.

Rehearse this once before you rely on it. It was never needed at the event.

Warnings:

- Back Office opens on the board only after a team solves Captive, and
  Captive needs the Pi's portal. Without the Pi, only teams that already
  solved Captive can play Back Office.
- The operator page shows the API at `http://<PI_ADDR>:8081`. On the laptop,
  `PI_ADDR` in the laptop's `pi-hub/event.env` must be the laptop's own
  address on the players' network, or the link points nowhere.
- The laptop's copy of `event.env` must hold the **same** `CAPTIVE_USER`,
  `CAPTIVE_PIN`, `MAINT_KEY` and `FLAG_BACKOFFICE` as the Pi.
- `BIND_ADDR=0.0.0.0` publishes on every network the laptop is on. Turn off
  the laptop's venue Wi-Fi and any internet sharing first. A laptop hotspot
  has no client isolation: players could reach each other.

Steps, from `pi-hub/` on the staff laptop (Docker running):

```sh
BIND_ADDR=0.0.0.0 docker compose -f backoffice/compose.yml --env-file event.env up -d --build
scripts/chain-smoke.sh 127.0.0.1      # must print OK
```

Players reach it on the laptop's hotspot or by cable, at
`http://<laptop address>:8080`.

## A player attacks other players (or the hub)

1. Ask them to stop. Point at the rules on the sign.
2. If they keep going, tell the CTF organizers.
3. Players cannot reach each other on the hub Wi-Fi (client isolation), and
   cannot reach SSH. If the hub slows down, restart the affected service.

## Common player questions

- "No login page": open a browser, go to `http://10.42.0.1/`. Not https.
- "My phone left the Wi-Fi": it has no internet on purpose. Choose "Use
  without internet" / "Stay connected".
- "I can't see the network": it is 5 GHz. Some old phones cannot see it.
- "Airwaves only shows one name": that is right. The name changes every 20
  seconds. Keep the Wi-Fi list open, or turn Wi-Fi off and on to rescan.
- "Is the flag case-sensitive?": yes, every flag.
- Anything else: "Check the hint on the board." Staff give no other hints.

## End of day (when scoring closes)

1. `sudo poweroff`, wait, unplug.
2. Pack the Pi, both SD cards, both supplies, the Alfa adapter and the
   leftover flag slips.
3. Keep the SD cards (they hold the flags) until scoring closes. Then
   wipe them.
