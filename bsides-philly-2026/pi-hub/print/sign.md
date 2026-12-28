# Table sign (print A3 or larger, landscape)

Holds no flags and no login values. Print page 1 as
the big sign facing the aisle. Page 2 is the asset label that goes on the
hub itself.

---

## Page 1: the sign

# BSides Philly CTF table: On Site

**Four challenges you can only solve here.** Find them on the CTF board
under **On Site**.

### 1. Join our Wi-Fi

- Network: **BSides-OWASP-CTF** (open, 5 GHz)
- It has **no internet**. That is on purpose. If your phone asks, choose
  "Use without internet" or "Stay connected".
- The login page should open by itself. If it does not, open a browser and
  go to **http://10.42.0.1/**

### 2. Captive (100) - phone

Log in to the hub.

> **The username is the hostname on the hub's asset label.**
> **The PIN is the last 4 digits of the hub's serial number.**

### 3. Airwaves (100) - phone

The hub is broadcasting a flag, one piece at a time.

- Stand near the table and **watch your Wi-Fi list**.
- A network named **CTF-1-...**, then **CTF-2-...**, and so on, shows up.
  **The name changes every 20 seconds.** Only one piece is on air at a time.
- Nobody can join it. Just read the names.
- Keep the list open for a minute or two. If it stops updating, turn Wi-Fi
  off and on to rescan.
- Put the pieces in order. Copy capitals exactly.

### 4. The Operator (300) - talk

Take a card from the box. Play the part. Get the admin code out of our
operator. Talk only.

### 5. Back Office (400) - laptop

Opens on the board after your team solves Captive. Bring a laptop.

### Rules

- **Do not attack other players** or their devices. Only the hub is in scope.
- **Do not unplug, open or touch the hub.** Ask staff if something breaks.
- **No personal data is kept**: no device logs, no request logs.
- This is not venue Wi-Fi. Never type a real password into it.

---

## Captive clue

How the login works (`portal/app.py` → `hub/auth.py`): the portal asks for
**Username** and **PIN**. The username is compared trimmed and
case-insensitive to `CAPTIVE_USER`; the PIN must match `CAPTIVE_PIN`
exactly. The login page says only that the printed sign tells you where to
find them; a wrong login says "Read the sign again". The same login opens
the Back Office (`:8080`).

The sign points at an **asset label** stuck on the hub's case
(page 2). Players have to come to the table and look at the device: the
classic "default credentials printed on the device" mistake.

Requirements this puts on `event.env`:

- `CAPTIVE_USER`: one hostname-style word, lowercase letters, digits and
  dashes, no spaces (example shape: `hub-` plus a word). Case does not matter
  to the portal.
- `CAPTIVE_PIN`: exactly 4 digits (the portal shows a number pad).

---

## Page 2: asset label (print on a sticker, about 6 x 4 cm)

Stick it on top of the hub's case, readable from the player side of the
table. Fill the placeholders by hand from `event.env` on the day; never
commit a filled-in copy.

```text
+-----------------------------------+
|  BSIDES PHILLY CTF - ON SITE HUB  |
|  Asset property of the CTF team   |
|                                   |
|  Hostname:  <CAPTIVE_USER>        |
|  Model:     RPi4-B  rev 1.2       |
|  Serial:    0425-1211-<CAPTIVE_PIN>|
|                                   |
|  Do not unplug. Ask staff.        |
+-----------------------------------+
```

The serial's first 8 digits are filler (any digits). Only the last 4 are the
PIN.
