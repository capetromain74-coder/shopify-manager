"""Browser-friendly access control for the KP SHOES manager."""
import os
import secrets
from datetime import timedelta
from urllib.parse import urlsplit

from flask import abort, redirect, render_template_string, request, session, url_for

LOGIN = """<!doctype html>
<html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Connexion | KP SHOES</title>
<h1>Connexion à Shopify Manager</h1>
{% if error %}<p role="alert">Identifiants incorrects.</p>{% endif %}
<form method="post" action="{{ url_for('kp_login') }}">
<input type="hidden" name="csrf" value="{{ csrf }}">
<p><label for="username">Identifiant</label>
<input id="username" name="username" autocomplete="username" required maxlength="128"></p>
<p><label for="password">Mot de passe</label>
<input id="password" type="password" name="password" autocomplete="current-password" required maxlength="512"></p>
<button type="submit">Se connecter</button>
</form></html>"""

def _equal(left, right):
    return secrets.compare_digest(left.encode("utf-8"), right.encode("utf-8"))

def _origin(url):
    try:
        parts = urlsplit(url)
        return (parts.scheme, parts.netloc)
    except ValueError:
        return ("", "")

def install_access_control(app, public_paths):
    password = os.environ.get("APP_PASSWORD", "")
    username = os.environ.get("APP_USERNAME", "Rom")
    signing_key = os.environ.get("APP_SESSION_SECRET", "")
    origin = _origin(os.environ.get("APP_ORIGIN") or os.environ.get("RENDER_EXTERNAL_URL", ""))
    ready = bool(len(password) >= 24 and len(signing_key) >= 32 and signing_key != password
                 and origin[0] == "https" and origin[1])
    if ready:
        app.config.update(
            SECRET_KEY=signing_key,
            SESSION_COOKIE_NAME="__Host-kps_manager",
            SESSION_COOKIE_PATH="/",
            SESSION_COOKIE_SECURE=True,
            SESSION_COOKIE_HTTPONLY=True,
            SESSION_COOKIE_SAMESITE="Strict",
            SESSION_REFRESH_EACH_REQUEST=False,
            PERMANENT_SESSION_LIFETIME=timedelta(hours=4),
        )

    def same_origin():
        header = request.headers.get("Origin")
        if header is not None:
            return _origin(header) == origin
        return _origin(request.referrer or "") == origin

    def login_page(error=False):
        if not session.get("_kp_login_csrf"):
            session["_kp_login_csrf"] = secrets.token_urlsafe(32)
        return (
            render_template_string(LOGIN, csrf=session["_kp_login_csrf"], error=error),
            401 if error else 200,
            {"Cache-Control": "no-store",
             "Content-Security-Policy": "default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
             "Referrer-Policy": "same-origin"},
        )

    @app.route("/connexion", methods=["GET", "POST"], endpoint="kp_login")
    def login():
        if request.method == "GET":
            if session.get("_kp_authenticated") is True:
                return redirect("/", code=303)
            return login_page()
        if request.content_length is None or request.content_length > 4096:
            abort(413)
        csrf = session.get("_kp_login_csrf", "")
        if not csrf or not _equal(request.form.get("csrf", ""), csrf):
            abort(403)
        username_ok = _equal(request.form.get("username", ""), username)
        password_ok = _equal(request.form.get("password", ""), password)
        if not (username_ok and password_ok):
            return login_page(error=True)
        session.clear()
        session.permanent = True
        session["_kp_authenticated"] = True
        return redirect("/", code=303)

    @app.route("/deconnexion", methods=["POST"], endpoint="kp_logout")
    def logout():
        session.clear()
        return redirect(url_for("kp_login"), code=303)

    @app.before_request
    def require_login():
        if request.path in public_paths or (
            request.path.startswith("/static/") and request.method in ("GET", "HEAD")
        ):
            return None
        if not ready:
            # Preserve existing owner access until session configuration is complete.
            # Missing password is never equivalent to authenticated.
            if not password or request.endpoint in ("kp_login", "kp_logout"):
                abort(503)
            auth = request.authorization
            if auth and auth.type == "basic" and auth.password and _equal(auth.password, password):
                return None
            return ("Accès réservé.", 401,
                    {"WWW-Authenticate": 'Basic realm="KP SHOES", charset="UTF-8"',
                     "Cache-Control": "no-store"})
        if request.method not in ("GET", "HEAD", "OPTIONS") and not same_origin():
            abort(403)
        if request.endpoint == "kp_login" or session.get("_kp_authenticated") is True:
            return None
        if request.path.startswith("/api/") or request.method not in ("GET", "HEAD"):
            return {"error": "Connexion requise"}, 401, {"Cache-Control": "no-store"}
        return redirect(url_for("kp_login"), code=303)
