"""Patient zero: 24 look-alike phishing emails plus mail and proxy logs; one was delivered and clicked."""
from __future__ import annotations

import io
import random
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

from challenges.patient_zero.facts import payload_label, tokens  # noqa: F401  (payload_label is the public API)
from lib.canon import ATTACKER_IP, DOMAIN, SEED, STAFF, T0, VICTIM_USER
from lib.config import Flags

N_PHISH = 24
N_BACKGROUND_MAIL = 1700
N_BACKGROUND_PROXY = 5200
ZIP_DATE = (2026, 12, 10, 0, 0, 0)
START = datetime(2026, 12, 8, 6, 0, tzinfo=T0.tzinfo)
SPAN = 2.2 * 86400  # phishing arrives Dec 8 06:00 to Dec 10 11:00
LOG_SPAN = 3.0 * 86400
VICTIM_SRC = "10.20.3.41"
MBX = "mbx01." + DOMAIN
MBX_IP = "10.20.1.15"
MX = "mx1"

_LABELS = ["docsview", "secureshare", "invoiceportal", "payrollhub", "hrforms", "filedrop", "scanbox",
           "orderstatus", "shiftswap", "vendorpay", "taxforms", "benefitsinfo", "ebill", "remitview",
           "poconfirm", "dispatchnotes", "pickuplist", "refundcenter", "voicemailplay", "faxviewer",
           "meetingnotes", "qualitydocs", "supplierhub", "claimsview", "wirealerts", "signdocs"]
_PARENTS = ["cloud-files.example", "docu-share.example", "secure-portal.example", "filebox-online.example",
            "work-forms.example", "sharepoint-secure.example", "e-billing.example", "pay-docs.example",
            "mail-attach.example", "vendor-connect.example", "myfiles-hub.example"]
_SENDER_DOMAINS = ["mailer-svc.example", "bulksend.example", "outbound-mail.example", "notify-hub.example",
                   "sendflow.example", "msgrelay.example", "postbox-co.example", "mailgrid.example",
                   "quickdeliver.example", "campaign-out.example"]
_RELAY_NAMES = ["smtp", "mta", "mailer", "outbound", "gw", "edge", "send", "bulk", "mx", "out", "post"]
_SUBJECTS = [
    "Invoice {n} is past due", "Shared document: Q4 delivery schedule", "Action required: confirm your payroll details",
    "Voicemail from {n} (0:42)", "Your package could not be delivered", "Updated benefits enrolment form",
    "Purchase order {n} needs approval", "Scanned document from the office printer", "Remittance advice {n}",
    "Please review: supplier contract renewal", "Missed fax: 3 pages", "Re: order {n} payment confirmation",
    "Password expires today", "Shift swap request pending", "Wire transfer notice {n}",
    "Tax form W-9 requested", "Meeting notes attached", "Refund issued for order {n}",
    "Quality audit documents", "Delivery manifest for Friday", "E-sign: staff handbook update",
    "Pickup list changed", "Account statement ready", "Claim {n} update",
]
_SENDERS = ["accounts", "billing", "no-reply", "support", "admin", "notifications", "docs", "payments",
            "hr-team", "dispatch", "orders", "service"]
_EXT_NAMES = ["Alex", "Jordan", "Sam", "Morgan", "Casey", "Taylor", "Riley", "Jamie"]
_UA = ["Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
       "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
       "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_2) AppleWebKit/605.1.15 Safari/605.1.15"]
_SITES = ["www.example.com", "weather.example", "news.example", "maps.example", "bank.example",
          "supplier-portal.example", "usps-tools.example", "fedex-track.example", "webmail.example",
          "search.example", "video.example", "docs.example", "*.cdn-assets.example", "*.static-files.example",
          "api.pos-vendor.example", "updates.winpatch.example", "ocsp.certs.example", "*.ads-serve.example",
          "recipes.example", "flour-wholesale.example"]
_BG_SENDER_DOMAINS = ["supplier-one.example", "flour-wholesale.example", "pos-vendor.example",
                      "bank-alerts.example", "newsletter-co.example", "freight-line.example"]


def _hex(rng: random.Random, n: int) -> str:
    return "".join(rng.choice("0123456789abcdef") for _ in range(n))


def _qid(rng: random.Random, used: set[str]) -> str:
    while True:
        q = "".join(rng.choice("0123456789ABCDEF") for _ in range(10))
        if q not in used:
            used.add(q)
            return q


def _ip(rng: random.Random) -> str:
    while True:
        ip = f"{rng.choice(['203.0.113', '198.51.100', '192.0.2'])}.{rng.randint(2, 250)}"
        if ip != ATTACKER_IP:
            return ip


def _ts_mail(t: datetime) -> str:
    return f"{t:%b} {t.day:2d} {t:%H:%M:%S}"


def _ts_proxy(t: datetime) -> str:
    return f"{t:%Y-%m-%dT%H:%M:%S%z}"


def _rfc2822(t: datetime) -> str:
    return t.strftime("%a, %d %b %Y %H:%M:%S %z")


def _clean(pool: list[str], banned: tuple[str, ...]) -> list[str]:
    return [x for x in pool if not any(b in x for b in banned)]


def _eml(*, mid: str, t: datetime, subject: str, sender: str, sdom: str, relay_host: str, relay_ip: str,
         client_ip: str, link: str, qid: str, rng: random.Random) -> bytes:
    name = rng.choice(_EXT_NAMES)
    lines = [
        f"Received: from {relay_host} ({relay_host} [{relay_ip}])",
        f"\tby {MX}.{DOMAIN} (Postfix) with ESMTPS id {qid}",
        f"\tfor <undisclosed-recipients:;>; {_rfc2822(t + timedelta(seconds=2))}",
        f"Received: from [{client_ip}] (helo=mail-client)",
        f"\tby {relay_host} with esmtpa (Exim 4.96) id {_hex(rng, 6)}-{_hex(rng, 6)}-{_hex(rng, 2)}",
        f"\t; {_rfc2822(t + timedelta(seconds=1))}",
        f"Message-ID: <{mid}@{sdom}>",
        f"Date: {_rfc2822(t)}",
        f"From: {name} via {sender.title()} <{sender}@{sdom}>",
        "To: undisclosed-recipients:;",
        f"Subject: {subject}",
        "MIME-Version: 1.0",
        'Content-Type: text/html; charset="utf-8"',
        "Content-Transfer-Encoding: 7bit",
        "",
        "<html><body>",
        "<p>Hello,</p>",
        f"<p>{subject}. Please open the secure link below to view the details; the link stays active for 48 hours.</p>",
        f'<p><a href="{link}">View document</a></p>',
        "<p>Thank you,<br>Accounts Team</p>",
        "</body></html>",
        "",
    ]
    return "\n".join(lines).encode()


def _lifecycle(rng, qid, t, mid_full, sender, client, rcpt, status, size):
    pid = rng.randint(1000, 30000)
    at = lambda s: t + timedelta(seconds=s)  # noqa: E731
    out = [
        (t, f"{MX} postfix/smtpd[{pid}]: {qid}: client={client}"),
        (at(0.1), f"{MX} postfix/cleanup[{pid + 1}]: {qid}: message-id=<{mid_full}>"),
        (at(0.2), f"{MX} postfix/qmgr[{pid + 2}]: {qid}: from=<{sender}>, size={size}, nrcpt=1 (queue active)"),
    ]
    d = round(rng.uniform(0.2, 1.4), 2)
    to = f"to=<{rcpt}@{DOMAIN}>, relay={MBX}[{MBX_IP}]:24"
    lmtp = f"{MX} postfix/lmtp[{pid + 3}]: {qid}: {to}"
    removed = f"{MX} postfix/qmgr[{pid + 2}]: {qid}: removed"
    if status == "sent":
        out.append((at(0.9), f"{lmtp}, delay={d}, delays=0.1/0/0.1/{d}, dsn=2.0.0, status=sent (250 2.0.0 OK)"))
        out.append((at(1.0), removed))
    elif status == "bounced":
        out.append((at(0.9), f"{lmtp}, delay={d}, delays=0.1/0/0.1/{d}, dsn=5.1.1, status=bounced "
                             f"(host {MBX}[{MBX_IP}] said: 550 5.1.1 <{rcpt}@{DOMAIN}>: Recipient address rejected: quarantined by policy)"))
        out.append((at(1.0), removed))
    else:
        out.append((at(30), f"{lmtp}, delay=30, delays=0.1/0/30/0, dsn=4.4.1, status=deferred "
                            f"(delivery temporarily suspended: connect to {MBX}[{MBX_IP}]:24: Connection timed out)"))
    return out


def _check_split(members: dict[str, bytes], victim: str, label: str, relay: str) -> None:
    """Each fact may appear only where the challenge allows; a short or common token trips this."""
    def where(tok: str) -> list[str]:
        return sorted(n for n, b in members.items() if tok.encode() in b)
    if where(victim) != ["maillog", "proxy.log"]:
        raise ValueError(f"patient_zero: victim token {victim!r} must appear only in maillog and proxy.log, found {where(victim)}")
    for what, tok in (("payload label", label), ("relay host", relay)):
        hits = where(tok)
        if len(hits) != 1 or not hits[0].endswith(".eml"):
            raise ValueError(f"patient_zero: {what} token {tok!r} must appear in exactly one .eml, found {hits}")
    if where(label) != where(relay):
        raise ValueError("patient_zero: label and relay tokens must come from the same .eml")


def build(flags: Flags, out: Path, seed: int = SEED) -> list[Path]:
    rng = random.Random(seed)
    victim, label, relay = tokens(flags)
    if victim != VICTIM_USER:
        raise ValueError("patient_zero: victim token must equal canon.VICTIM_USER")
    banned = (victim, label, relay)

    labels = _clean(_LABELS, banned)
    parents = _clean(_PARENTS, banned)
    sdoms = _clean(_SENDER_DOMAINS, banned)
    relay_pool = _clean([f"{n}{k}" for n in _RELAY_NAMES for k in range(1, 20)], banned)
    staff = [p["user"] for p in STAFF]
    others = [u for u in staff if u != victim]
    src_of = {u: f"10.20.{1 + i % 7}.{20 + (i * 37) % 200}" for i, u in enumerate(others)}
    src_of[victim] = VICTIM_SRC

    times = sorted(START + timedelta(seconds=rng.uniform(0, SPAN)) for _ in range(N_PHISH))
    real_idx = rng.randrange(8, N_PHISH - 4)
    kinds = ["sent"] * 9 + ["bounced_click"] * 6 + ["bounced"] * 4 + ["deferred"] * 4
    rng.shuffle(kinds)
    kinds.insert(real_idx, "real")
    subjects = _SUBJECTS[:]
    rng.shuffle(subjects)
    decoy_labels = iter(rng.sample(labels, N_PHISH - 1))
    used_q: set[str] = set()
    used_mid: set[str] = set()
    mail_events: list[tuple[datetime, int, str]] = []
    proxy_events: list[tuple[datetime, int, str]] = []
    seq = 0

    def add(bucket, t, text):
        nonlocal seq
        seq += 1
        bucket.append((t, seq, text))

    def new_mid(t):
        while True:
            m = f"{t:%Y%m%d%H%M%S}.{_hex(rng, 12)}"
            if m not in used_mid:
                used_mid.add(m)
                return m

    def proxy_line(t, user, url, status, size, cat):
        add(proxy_events, t, f"{_ts_proxy(t)} proxy01 user={user} src={src_of[user]} method=GET url={url} "
                             f'status={status} bytes={size} cat={cat} ua="{rng.choice(_UA)}"')

    emls: dict[str, bytes] = {}
    for i, (t, kind) in enumerate(zip(times, kinds)):
        mid = new_mid(t)
        sender, sdom, parent = rng.choice(_SENDERS), rng.choice(sdoms), rng.choice(parents)
        lab, rname = (label, relay) if kind == "real" else (next(decoy_labels), rng.choice(relay_pool))
        rip, cip, qid = _ip(rng), _ip(rng), _qid(rng, used_q)
        raw = _eml(mid=mid, t=t, subject=subjects[i].format(n=rng.randint(10000, 99999)), sender=sender,
                   sdom=sdom, relay_host=f"{rname}.{sdom}", relay_ip=rip, client_ip=cip,
                   link=f"https://{lab}.{parent}/open?m={mid}", qid=qid, rng=rng)
        emls[f"mail/msg-{i + 1:03d}.eml"] = raw
        rcpt, status = {
            "real": (victim, "sent"), "sent": (rng.choice(staff), "sent"),
            "bounced_click": (rng.choice(others), "bounced"), "bounced": (rng.choice(staff), "bounced"),
            "deferred": (rng.choice(staff), "deferred"),
        }[kind]
        for tt, x in _lifecycle(rng, qid, t + timedelta(seconds=2), f"{mid}@{sdom}", f"{sender}@{sdom}",
                                f"unknown[{rip}]", rcpt, status, len(raw) + rng.randint(200, 900)):
            add(mail_events, tt, x)
        if kind == "real":
            proxy_line(t + timedelta(minutes=rng.randint(25, 80), seconds=rng.randint(0, 59)), victim,
                       f"https://*.{parent}/open?m={mid}", 200, rng.randint(900, 6000), "newly-registered")
        elif kind == "bounced_click":
            proxy_line(t + timedelta(minutes=rng.randint(10, 600)), rng.choice(others),
                       f"https://*.{parent}/open?m={mid}", 200, rng.randint(900, 6000), "newly-registered")

    for _ in range(N_BACKGROUND_MAIL):
        t = START + timedelta(seconds=rng.uniform(0, LOG_SPAN))
        mid = new_mid(t)
        if rng.random() < 0.4:
            sdom, sender = DOMAIN, f"{rng.choice(staff)}@{DOMAIN}"
            client = f"unknown[10.20.{rng.randint(1, 8)}.{rng.randint(2, 250)}]"
        else:
            sdom = rng.choice(_BG_SENDER_DOMAINS)
            sender, client = f"{rng.choice(_SENDERS)}@{sdom}", f"unknown[{_ip(rng)}]"
        status = rng.choices(["sent", "bounced", "deferred"], [93, 4, 3])[0]
        for tt, x in _lifecycle(rng, _qid(rng, used_q), t, f"{mid}@{sdom}", sender, client, rng.choice(staff),
                                status, rng.randint(1500, 400000)):
            add(mail_events, tt, x)
    for _ in range(300):
        t = START + timedelta(seconds=rng.uniform(0, LOG_SPAN))
        add(mail_events, t, f"{MX} postfix/anvil[{rng.randint(1000, 30000)}]: statistics: max connection rate "
                            f"{rng.randint(1, 9)}/60s for (smtp:{_ip(rng)}) at {_ts_mail(t)}")

    for _ in range(N_BACKGROUND_PROXY):
        t = START + timedelta(seconds=rng.uniform(0, LOG_SPAN))
        path = rng.choice(["", "index.html", "api/v1/items", "assets/app.js", "search?q=pretzel"])
        proxy_line(t, rng.choice(staff), f"https://{rng.choice(_SITES)}/{path}",
                   rng.choice([200, 200, 200, 204, 301, 304, 404]), rng.randint(200, 90000),
                   rng.choice(["business", "news", "search", "web-services", "cdn"]))

    mail_events.sort(key=lambda e: (e[0], e[1]))
    proxy_events.sort(key=lambda e: (e[0], e[1]))
    members = dict(emls)
    members["maillog"] = "".join(f"{_ts_mail(t)} {x}\n" for t, _, x in mail_events).encode()
    members["proxy.log"] = "".join(f"{x}\n" for _, _, x in proxy_events).encode()
    _check_split(members, victim, label, relay)

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "phish.zip"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for name in sorted(members):
            info = zipfile.ZipInfo(name, ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, members[name])
    path.write_bytes(buf.getvalue())
    return [path]
