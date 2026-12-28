"""Back Office maintenance API (:8081). Step 3 of the chain: IDOR on ticket ids.

The list shows only the caller's tickets; the detail route has no owner
check. Tickets are an in-memory tuple built at startup: no files, no writes,
nothing a player can change or delete.
"""
from __future__ import annotations

import hmac
import logging
import os
import re

from flask import Flask, jsonify, request

from hub.config import Config, config_from_env, load_config

FIRST_ID, LAST_ID = 1000, 1041
GUEST_IDS = range(1037, 1042)
_ID = re.compile(r"^[0-9]{1,6}$")

FILLER = (
    ("av-tech", "Projector in track 2 flickers"),
    ("hub-admin", "Rotate portal banner"),
    ("staff", "Lanyards running low"),
    ("av-tech", "Mic battery swap"),
    ("staff", "Table power strip loose"),
    ("hub-admin", "Check DHCP pool size"),
)


def build_tickets(cfg: Config) -> dict[int, dict]:
    tickets = {
        FIRST_ID: {
            "id": FIRST_ID,
            "owner": "hub-admin",
            "subject": "Hub admin recovery code",
            "body": f"Keep this safe: {cfg.flag_backoffice}",
        }
    }
    for i in range(FIRST_ID + 1, LAST_ID + 1):
        if i in GUEST_IDS:
            n = i - GUEST_IDS.start + 1
            tickets[i] = {"id": i, "owner": "guest", "subject": f"Guest Wi-Fi question #{n}",
                          "body": "Closed: works as intended."}
        else:
            owner, subject = FILLER[i % len(FILLER)]
            tickets[i] = {"id": i, "owner": owner, "subject": subject, "body": "Resolved."}
    return tickets


def create_maint(cfg: Config) -> Flask:
    logging.getLogger("werkzeug").disabled = True
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 1024
    tickets = build_tickets(cfg)
    key = cfg.maint_key.encode()

    def authorised() -> bool:
        return hmac.compare_digest(request.headers.get("X-Maint-Key", "").encode(), key)

    def err(status: int, message: str):
        return jsonify(error=message), status

    @app.get("/")
    def index():
        return jsonify(service="hub maintenance API", auth="X-Maint-Key header",
                       endpoints=["/v1/tickets", "/v1/tickets/<id>"])

    @app.get("/v1/tickets")
    def list_tickets():
        if not authorised():
            return err(401, "missing or wrong X-Maint-Key")
        mine = [{k: t[k] for k in ("id", "owner", "subject")}
                for t in tickets.values() if t["owner"] == "guest"]
        return jsonify(mine)

    @app.get("/v1/tickets/<ticket_id>")
    def get_ticket(ticket_id: str):
        if not authorised():
            return err(401, "missing or wrong X-Maint-Key")
        if not _ID.fullmatch(ticket_id) or int(ticket_id) not in tickets:
            return err(404, "no such ticket")
        return jsonify(tickets[int(ticket_id)])

    @app.errorhandler(404)
    def not_found(_e):
        return err(404, "not found")

    @app.errorhandler(405)
    def bad_method(_e):
        return err(405, "method not allowed")

    @app.errorhandler(413)
    def too_large(_e):
        return err(413, "request too large")

    @app.after_request
    def headers(resp):
        resp.headers["Cache-Control"] = "no-store"
        return resp

    return app


def app_from_env() -> Flask:
    """gunicorn entry point. EVENT_ENV names an env file; without it the
    role's keys are read from the process environment (compose env_file, systemd).
    Only this role's keys reach the Config (hub.config.ROLE_KEYS).
    """
    path = os.environ.get("EVENT_ENV")
    return create_maint(load_config(path, "maint") if path else config_from_env(os.environ, "maint"))
