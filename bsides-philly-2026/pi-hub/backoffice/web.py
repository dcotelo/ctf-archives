"""Back Office operator web (:8080). Step 1-2 of the chain: log in, forge the role."""
from __future__ import annotations

import logging
import os

from flask import Flask, make_response, redirect, render_template_string, request

from backoffice.token import decode, encode
from hub.auth import check_login
from hub.config import Config, config_from_env, load_config

COOKIE = "ops_session"

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hub Back Office</title>
<style>body{font-family:system-ui,sans-serif;max-width:40rem;margin:2rem auto;padding:0 1rem}
code,pre{background:#eee;padding:.1rem .3rem}.err{color:#a00}</style></head>
<body><h1>BSides Philly CTF &mdash; Hub Back Office</h1>{{ body|safe }}</body></html>"""

LOGIN = """<p>Staff and hub users only. Same login as the Wi-Fi portal.</p>
{% if error %}<p class="err">Login failed.</p>{% endif %}
<form method="post" action="/login">
<p><label>Username <input name="user" autocomplete="off"></label></p>
<p><label>PIN <input name="pin" type="password" autocomplete="off"></label></p>
<p><button type="submit">Log in</button></p></form>"""

HOME = """<p>Signed in as <b>{{ user }}</b>, role <b>{{ role }}</b>.</p>
<ul><li><a href="/operator">Operator tools</a> (role <code>operator</code> only)</li>
<li><a href="/logout">Log out</a></li></ul>"""

OPERATOR = """<p>Operator tools. Signed in as <b>{{ user }}</b>.</p>
<h2>Maintenance API</h2>
<p>Base URL: <code>{{ maint_url }}</code></p>
<p>Send header <code>X-Maint-Key: {{ maint_key }}</code> on every request.</p>
<ul><li><code>GET /v1/tickets</code> &mdash; your open tickets</li>
<li><code>GET /v1/tickets/&lt;id&gt;</code> &mdash; one ticket</li></ul>"""


def _page(inner: str, status: int = 200, **ctx):
    # inner is rendered (and autoescaped) first, so a forged user name stays text.
    return render_template_string(PAGE, body=render_template_string(inner, **ctx)), status


def create_web(cfg: Config) -> Flask:
    logging.getLogger("werkzeug").disabled = True
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 4096
    maint_url = f"http://{cfg.pi_addr}:8081"

    def session() -> dict | None:
        return decode(request.cookies.get(COOKIE))

    @app.get("/")
    def index():
        if session():
            return redirect("/home")
        return _page(LOGIN, error=False)

    @app.post("/login")
    def login():
        if not check_login(cfg, request.form.get("user", ""), request.form.get("pin", "")):
            return _page(LOGIN, 401, error=True)
        resp = make_response(redirect("/home"))
        resp.set_cookie(COOKIE, encode({"user": "guest", "role": "guest"}),
                        httponly=True, samesite="Lax")
        return resp

    @app.get("/home")
    def home():
        s = session()
        if not s:
            return redirect("/")
        return _page(HOME, user=str(s.get("user", "?")), role=str(s.get("role", "?")))

    @app.get("/operator")
    def operator():
        s = session()
        if not s or s.get("role") != "operator":
            return _page("<p>Forbidden: operators only.</p>", 403)
        return _page(OPERATOR, user=str(s.get("user", "?")), maint_url=maint_url,
                     maint_key=cfg.maint_key)

    @app.get("/logout")
    def logout():
        resp = make_response(redirect("/"))
        resp.delete_cookie(COOKIE)
        return resp

    @app.errorhandler(404)
    def not_found(_e):
        return _page("<p>Not found.</p>", 404)

    @app.errorhandler(405)
    def bad_method(_e):
        return _page("<p>Method not allowed.</p>", 405)

    @app.errorhandler(413)
    def too_large(_e):
        return _page("<p>Request too large.</p>", 413)

    @app.after_request
    def headers(resp):
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        return resp

    return app


def app_from_env() -> Flask:
    """gunicorn entry point. EVENT_ENV names an env file; without it the
    role's keys are read from the process environment (compose env_file, systemd).
    Only this role's keys reach the Config (hub.config.ROLE_KEYS).
    """
    path = os.environ.get("EVENT_ENV")
    return create_web(load_config(path, "web") if path else config_from_env(os.environ, "web"))
