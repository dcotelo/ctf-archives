#!/usr/bin/env bash
# Provision the BSides Pi hub. Idempotent: a second run changes nothing.
#   sudo pi/install.sh <event.env>
# Run from the pi-hub directory copied to the Pi. Needs internet once (apt,
# pip, docker pull); the hub itself runs offline.
set -euo pipefail

ENV_SRC="${1:-}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
APP=/opt/bsides-hub
CONF=/etc/bsides-hub
COUNTRY=US

if [ "$(id -u)" -ne 0 ]; then echo "run with sudo" >&2; exit 1; fi
if [ -z "$ENV_SRC" ] || [ ! -r "$ENV_SRC" ]; then
  echo "usage: sudo $0 <event.env>" >&2; exit 2
fi
step() { printf '\n== %s\n' "$1"; }
env_value() { sed -n "s/^$1=//p" "$ENV_SRC" | tail -n1; }
# The units name the radios wlhub/wlair and bind to PI_ADDR; the env must agree.
for pair in MAIN_IFACE=wlhub AIRWAVES_IFACE=wlair; do
  if [ "$(env_value "${pair%%=*}")" != "${pair#*=}" ]; then
    echo "event.env must set $pair on the Pi" >&2; exit 2
  fi
done
if [ "$(env_value BIND_ADDR)" != "$(env_value PI_ADDR)" ]; then
  echo "event.env: BIND_ADDR must equal PI_ADDR on the Pi" >&2; exit 2
fi

step "packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq hostapd dnsmasq nftables python3-venv rsync iw rfkill ca-certificates curl >/dev/null
if ! command -v docker >/dev/null; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  # shellcheck disable=SC1091
  . /etc/os-release
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian ${VERSION_CODENAME} stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -qq
  apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-compose-plugin >/dev/null
fi
# Packages start their own default instances; the hub uses its own units.
systemctl disable --now hostapd dnsmasq >/dev/null 2>&1 || true

step "radio names (by driver, stable across reboots)"
install -m 0644 "$HERE/pi/network/10-wlhub.link" /etc/systemd/network/10-wlhub.link
install -m 0644 "$HERE/pi/network/10-wlair.link" /etc/systemd/network/10-wlair.link
install -m 0644 "$HERE/pi/network/99-bsides-unmanaged.conf" /etc/NetworkManager/conf.d/99-bsides-unmanaged.conf
rfkill unblock wlan || true
if command -v raspi-config >/dev/null; then raspi-config nonint do_wifi_country "$COUNTRY" || true; fi

step "staff address on eth0 (192.168.77.1/24 next to DHCP)"
ETH_CON="$(nmcli -t -f NAME,DEVICE con show | awk -F: '$2=="eth0"{print $1; exit}')"
if [ -n "$ETH_CON" ] && ! nmcli -g ipv4.addresses con show "$ETH_CON" | grep -q '192.168.77.1/24'; then
  nmcli con mod "$ETH_CON" +ipv4.addresses 192.168.77.1/24
  nmcli con up "$ETH_CON" >/dev/null || true
fi

step "mDNS on eth0 only"
sed -i 's/^#\?allow-interfaces=.*/allow-interfaces=eth0/' /etc/avahi/avahi-daemon.conf
systemctl restart avahi-daemon

step "app + config"
install -d -m 0755 "$APP" "$CONF" "$CONF/rendered"
rsync -a --delete --exclude .venv --exclude __pycache__ --exclude .pytest_cache --exclude event.env \
  "$HERE/" "$APP/src/"
install -m 0600 -o root -g root "$ENV_SRC" "$CONF/event.env"
# compose.yml reads ../event.env relative to backoffice/; point it at the root-only copy.
ln -sfn "$CONF/event.env" "$APP/src/event.env"
if [ ! -x "$APP/venv/bin/python" ]; then python3 -m venv "$APP/venv"; fi
"$APP/venv/bin/pip" install -q --disable-pip-version-check -r "$APP/src/requirements.txt"
(cd "$APP/src" && "$APP/venv/bin/python" -m hub.render "$CONF/event.env" "$CONF/rendered" >/dev/null)

step "firewall, sysctl, journald, docker"
install -m 0644 "$HERE/pi/nftables.conf" /etc/nftables.conf
systemctl enable nftables >/dev/null
nft -f /etc/nftables.conf
printf 'net.ipv4.ip_forward=0\nnet.ipv6.conf.all.forwarding=0\n' > /etc/sysctl.d/90-bsides.conf
sysctl -q --system
install -d /etc/systemd/journald.conf.d
printf '[Journal]\nStorage=volatile\n' > /etc/systemd/journald.conf.d/90-bsides.conf
systemctl restart systemd-journald
install -d /etc/docker
install -m 0644 "$HERE/pi/docker-daemon.json" /etc/docker/daemon.json
systemctl restart docker

step "units"
for u in "$HERE"/pi/systemd/*; do install -m 0644 "$u" "/etc/systemd/system/$(basename "$u")"; done
systemctl daemon-reload
udevadm control --reload
systemctl enable bsides-net.service bsides-hostapd@wlhub.service bsides-hostapd@wlair.service \
  bsides-dnsmasq.service bsides-portal.service bsides-backoffice.service \
  bsides-airwaves-rotate.service >/dev/null

step "build Back Office image"
# One build, not compose's per-service builds: web and maint share the image
# tag and race. Host network because the daemon gives bridge builds no route.
(cd "$APP/src" && docker build -q --network host -f backoffice/Dockerfile -t bsides-hub-backoffice:local . >/dev/null)

echo
echo "Installed. Reboot so the radios take their names (wlhub, wlair): sudo reboot"
echo "Then: sudo $APP/src/pi/verify-pi.sh"
