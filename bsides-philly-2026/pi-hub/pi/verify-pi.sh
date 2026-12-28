#!/usr/bin/env bash
# shellcheck disable=SC2016,SC2034  # check bodies are eval-ed later, on purpose
# On-Pi safety and function checks for the BSides hub. Every failed check
# prints "FAIL: <what>"; exit 1 if any failed. Never prints a flag.
#   sudo /opt/bsides-hub/src/pi/verify-pi.sh            setup / rehearsal
#   sudo /opt/bsides-hub/src/pi/verify-pi.sh --event    also fails on setup-only leftovers
set -u
CONF=/etc/bsides-hub
EVENT=0
[ "${1:-}" = "--event" ] && EVENT=1
FAILS=0
fail() { echo "FAIL: $1"; FAILS=$((FAILS + 1)); }
ok() { echo "ok:   $1"; }
check() { if eval "$2" >/dev/null 2>&1; then ok "$1"; else fail "$1"; fi; }

if [ "$(id -u)" -ne 0 ]; then echo "run with sudo" >&2; exit 2; fi
PI_ADDR="$(sed -n 's/^PI_ADDR=//p' "$CONF/event.env" | tail -n1)"
MAIN_SSID="$(sed -n 's/^MAIN_SSID=//p' "$CONF/event.env" | tail -n1)"

# No internet path
check "ip_forward is 0" '[ "$(sysctl -n net.ipv4.ip_forward)" = 0 ]'
check "no NAT/masquerade rules" '! nft list ruleset | grep -q masquerade'
check "forward chain drops" 'nft list chain inet bsides forward | grep -q "policy drop"'

# Firewall on the radios
check "input chain policy drop" 'nft list chain inet bsides input | grep -q "policy drop"'
check "ssh not open on Wi-Fi" '! nft list chain inet bsides input | grep "wl\*" | grep -qw 22'
check "containers cannot open host connections" 'nft list chain inet bsides input | grep -q "docker0"'

# Radios and SSIDs
check "players radio wlhub exists" 'ip link show wlhub'
check "airwaves radio wlair exists" 'ip link show wlair'
check "wlhub has $PI_ADDR" 'ip -4 addr show wlhub | grep -q "inet $PI_ADDR/"'
for f in "$CONF"/rendered/hostapd-*.conf; do
  n_ssid=$(grep -c '^ssid=' "$f"); n_iso=$(grep -c '^ap_isolate=1' "$f")
  check "client isolation on every BSS in $(basename "$f")" "[ $n_ssid -gt 0 ] && [ $n_ssid -eq $n_iso ]"
  # SSIDs carry flag pieces: name them by position, never by value.
  n=0
  while IFS= read -r s; do
    n=$((n + 1))
    check "SSID $n in $(basename "$f") <= 32 bytes" "[ \$(printf %s '$s' | wc -c) -le 32 ]"
  done < <(sed -n 's/^ssid=//p' "$f")
done
ROT="$CONF/rendered/airwaves-rotation.json"
if [ -e "$ROT" ]; then
  check "rotation plan root-only" '[ "$(stat -c %a "$ROT")" = 600 ]'
  check "Airwaves rotator running" 'systemctl is-active bsides-airwaves-rotate'
  # Two samples one interval apart must differ: the name is actually moving.
  ROT_S="$(sed -n 's/.*"interval": *\([0-9]*\).*/\1/p' "$ROT")"
  check "Airwaves SSID changes every ${ROT_S}s" \
    'a="$(iw dev wlair info | sed -n "s/^[[:space:]]*ssid //p")"; sleep $((ROT_S + 3)); b="$(iw dev wlair info | sed -n "s/^[[:space:]]*ssid //p")"; [ -n "$a" ] && [ -n "$b" ] && [ "$a" != "$b" ]'
fi
check "main SSID names the CTF" 'printf %s "$MAIN_SSID" | grep -q CTF'
check "hostapd wlhub running" 'systemctl is-active bsides-hostapd@wlhub'
check "hostapd wlair running" 'systemctl is-active bsides-hostapd@wlair'
check "wlhub in AP mode" 'iw dev wlhub info | grep -q "type AP"'
check "wlair in AP mode" 'iw dev wlair info | grep -q "type AP"'

# No personal-data logs
check "dnsmasq running" 'systemctl is-active bsides-dnsmasq'
check "dnsmasq leases on tmpfs" 'grep -q "^dhcp-leasefile=/run/" $CONF/rendered/dnsmasq-hub.conf'
check "dnsmasq not logging queries/DHCP" '! grep -Eq "^log-(queries|dhcp)" $CONF/rendered/dnsmasq-hub.conf'
check "journal is volatile" 'grep -rqs "^Storage=volatile" /etc/systemd/journald.conf.d/'
check "mDNS only on eth0" 'grep -q "^allow-interfaces=eth0" /etc/avahi/avahi-daemon.conf'

# Services
check "portal running" 'systemctl is-active bsides-portal'
check "portal answers on $PI_ADDR:80" 'curl -fsS -m 5 "http://$PI_ADDR/" | grep -q "BSides Philly CTF"'
check "captive probe redirects" '[ "$(curl -s -m 5 -o /dev/null -w %{http_code} -H "Host: captive.apple.com" "http://$PI_ADDR/hotspot-detect.html")" = 302 ]'
for c in $(docker ps -q --filter label=com.docker.compose.project=backoffice); do
  name=$(docker inspect -f '{{.Name}}' "$c")
  check "container $name read-only" '[ "$(docker inspect -f "{{.HostConfig.ReadonlyRootfs}}" '"$c"')" = true ]'
done
check "two Back Office containers up" '[ "$(docker ps -q --filter label=com.docker.compose.project=backoffice | wc -l)" -eq 2 ]'

# Least privilege: each process gets only its role's keys. Key names only, never values.
PORTAL_ENV="$CONF/rendered/portal.env"
WEB_ENV="$CONF/rendered/backoffice-web.env"
MAINT_ENV="$CONF/rendered/backoffice-maint.env"
has_key() { grep -q "^$2=" "$1"; }
# FLAG_PREFIX is the flag format, not a flag; leave it out of the flag list.
flag_keys() { sed -n 's/^\(FLAG_[A-Z_]*\)=.*/\1/p' | grep -v '^FLAG_PREFIX$' | sort -u | tr '\n' ' '; }
for f in "$PORTAL_ENV" "$WEB_ENV" "$MAINT_ENV"; do
  b=$(basename "$f")
  check "$b exists" '[ -f "$f" ]'
  check "$b root-only (600)" '[ "$(stat -c %a "$f")" = 600 ]'
  check "$b has no FLAG_AIRWAVES or FLAG_OPERATOR" '[ -f "$f" ] && ! has_key "$f" FLAG_AIRWAVES && ! has_key "$f" FLAG_OPERATOR'
done
check "portal.env has no FLAG_BACKOFFICE or MAINT_KEY" '[ -f "$PORTAL_ENV" ] && ! has_key "$PORTAL_ENV" FLAG_BACKOFFICE && ! has_key "$PORTAL_ENV" MAINT_KEY'
check "backoffice-web.env has no FLAG_ key" '[ -f "$WEB_ENV" ] && ! grep -q "^FLAG_" "$WEB_ENV"'
check "backoffice-maint.env has no FLAG_CAPTIVE or CAPTIVE_PIN" '[ -f "$MAINT_ENV" ] && ! has_key "$MAINT_ENV" FLAG_CAPTIVE && ! has_key "$MAINT_ENV" CAPTIVE_PIN'
container_env() {
  local c
  c=$(docker ps -q --filter label=com.docker.compose.project=backoffice --filter "label=com.docker.compose.service=$1" | head -n1)
  [ -n "$c" ] || return 1
  docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$c"
}
check "web container env has no FLAG_ key" 'e="$(container_env web)" && ! printf "%s\n" "$e" | grep -q "^FLAG_"'
check "maint container env has only FLAG_BACKOFFICE among flags" 'e="$(container_env maint)" && [ "$(printf "%s\n" "$e" | flag_keys)" = "FLAG_BACKOFFICE " ]'
check "Back Office chain returns its flag" 'EVENT_ENV=$CONF/event.env /opt/bsides-hub/src/scripts/chain-smoke.sh "$PI_ADDR"'

# Setup leftovers
if [ -e /etc/sudoers.d/90-setup ]; then
  if [ $EVENT = 1 ]; then fail "setup passwordless sudo still enabled (/etc/sudoers.d/90-setup)"
  else echo "warn: setup passwordless sudo still enabled (remove before the event)"; fi
fi

echo
if [ $FAILS -gt 0 ]; then echo "$FAILS check(s) failed"; exit 1; fi
echo "all checks passed"
