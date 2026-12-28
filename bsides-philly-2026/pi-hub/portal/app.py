"""Captive portal ("Captive", 100 pts).

Stateless on purpose: the flag is the POST /login response body and no cookie
is set, because the iOS captive sheet keeps no cookies. No page carries JS and
nothing logs requests (no IP/MAC kept).
"""
from __future__ import annotations

import logging
import os

from flask import Flask, redirect, render_template, request

from hub.auth import check_login
from hub.config import Config, config_from_env, load_config

# OS connectivity probes. They must never get the "Success"/204 answer, or the
# phone closes the captive sheet and the player loses the flag page.
PROBES = (
    "/hotspot-detect.html",
    "/library/test/success.html",
    "/generate_204",
    "/gen_204",
    "/connecttest.txt",
    "/ncsi.txt",
)


def create_app(cfg: Config) -> Flask:
    logging.getLogger("werkzeug").disabled = True
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 4096
    portal_url = f"http://{cfg.pi_addr}/"
    backoffice_url = f"http://{cfg.pi_addr}:8080"

    def to_portal():
        return redirect(portal_url, code=302)

    for path in PROBES:
        app.add_url_rule(path, f"probe{path}", to_portal)

    @app.get("/")
    def login_form():
        return render_template("login.html", error=False)

    @app.post("/login")
    def login():
        if check_login(cfg, request.form.get("user", ""), request.form.get("pin", "")):
            return render_template("flag.html", flag=cfg.flag_captive, backoffice_url=backoffice_url)
        return render_template("login.html", error=True)

    @app.errorhandler(404)
    @app.errorhandler(405)
    def anything_else(_err):
        return to_portal()

    @app.errorhandler(413)
    def too_large(_err):
        return render_template("login.html", error=True), 413

    @app.after_request
    def no_store(resp):
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'"
        return resp

    return app


def app_from_env() -> Flask:
    """gunicorn entry point. EVENT_ENV names an env file; without it the
    role's keys are read from the process environment (compose env_file, systemd).
    Only this role's keys reach the Config (hub.config.ROLE_KEYS).
    """
    path = os.environ.get("EVENT_ENV")
    return create_app(load_config(path, "portal") if path else config_from_env(os.environ, "portal"))
