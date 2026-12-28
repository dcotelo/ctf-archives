"""Player path: cross-check Message-IDs (delivered in maillog, clicked in proxy.log), then read the three facts."""
from __future__ import annotations

import email
import re
import zipfile
from pathlib import Path


def solve(files: list[Path], known: dict[str, str]) -> str:
    with zipfile.ZipFile(files[0]) as zf:
        emls = {n: zf.read(n) for n in zf.namelist() if n.endswith(".eml")}
        maillog = zf.read("maillog").decode()
        proxy = zf.read("proxy.log").decode()

    qid_of = {m.group(2): m.group(1) for m in re.finditer(r"(\w+): message-id=<([^>]+)>", maillog)}
    delivered = {m.group(1) for m in re.finditer(r"(\w+): to=<[^>]+>.*status=sent", maillog)}
    clicked = {m.group(2): m.group(1) for m in re.finditer(r"user=(\S+) .*[?&]m=(\S+) ", proxy)}

    for raw in emls.values():
        msg = email.message_from_bytes(raw)
        mid = msg["Message-ID"].strip("<>")
        local = mid.split("@")[0]
        if qid_of.get(mid) in delivered and local in clicked:
            victim = clicked[local]
            label = re.search(r"https://([a-z0-9]+)\.", msg.get_payload()).group(1)
            top = msg.get_all("Received")[0]
            relay = re.match(r"from (\S+?)\.", top).group(1)
            return known["_prefix"] + "{" + f"{victim}_{label}_{relay}" + "}"
    raise ValueError("no email was both delivered and clicked")
