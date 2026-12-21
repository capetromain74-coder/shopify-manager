import re
import secrets
import unittest
from unittest.mock import patch

from flask import Flask
from manager_auth import install_access_control

ORIGIN = "https://manager.example"
PASSWORD = secrets.token_urlsafe(32)
KEY = secrets.token_urlsafe(48)

class AccessControlTests(unittest.TestCase):
    def make_client(self, **overrides):
        app = Flask(__name__)
        app.add_url_rule("/", "home", lambda: "manager")
        app.add_url_rule("/health", "health", lambda: "ok")
        app.add_url_rule("/api/update", "update", lambda: {"ok": True}, methods=["POST"])
        env = dict(APP_PASSWORD=PASSWORD, APP_USERNAME="owner",
                   APP_SESSION_SECRET=KEY, RENDER_EXTERNAL_URL=ORIGIN)
        env.update(overrides)
        with patch.dict("os.environ", env, clear=True):
            install_access_control(app, ("/health", "/api/price/run"))
        return app.test_client()

    def login(self, client, password=PASSWORD, origin=ORIGIN, fake_csrf=False):
        form = client.get("/connexion", base_url=ORIGIN)
        csrf = re.search(rb'name="csrf" value="([^"]+)"', form.data).group(1).decode()
        return client.post("/connexion", base_url=ORIGIN, headers={"Origin": origin},
                           data={"username": "owner", "password": password,
                                 "csrf": "wrong" if fake_csrf else csrf})

    def test_guest_sees_browser_form_without_basic_challenge(self):
        client = self.make_client()
        response = client.get("/", base_url=ORIGIN, follow_redirects=True)
        self.assertIn(b'autocomplete="current-password"', response.data)
        self.assertNotIn("WWW-Authenticate", response.headers)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(client.get("/health", base_url=ORIGIN).status_code, 200)
        self.assertEqual(client.get("/", base_url=ORIGIN, auth=("owner", PASSWORD)).status_code, 303)
        self.assertEqual(client.post("/api/update", base_url=ORIGIN,
                         headers={"Origin": ORIGIN}).status_code, 401)

    def test_login_and_same_origin_api(self):
        client = self.make_client()
        response = self.login(client)
        self.assertEqual(response.status_code, 303)
        cookie = response.headers["Set-Cookie"]
        for token in ("__Host-kps_manager=", "Secure", "HttpOnly", "SameSite=Strict", "Path=/"):
            self.assertIn(token, cookie)
        self.assertEqual(client.get("/", base_url=ORIGIN).data, b"manager")
        self.assertEqual(client.post("/api/update", base_url=ORIGIN,
                         headers={"Origin": ORIGIN}).status_code, 200)
        self.assertEqual(client.post("/api/update", base_url=ORIGIN,
                         headers={"Origin": "https://elsewhere.example"}).status_code, 403)

    def test_wrong_password_and_forged_login(self):
        for kwargs, expected in (({"password": "no"}, 401),
                                  ({"origin": "https://elsewhere.example"}, 403),
                                  ({"fake_csrf": True}, 403)):
            client = self.make_client()
            self.assertEqual(self.login(client, **kwargs).status_code, expected)
            self.assertEqual(client.get("/", base_url=ORIGIN).status_code, 303)

    def test_logout_invalidates_current_browser_session(self):
        client = self.make_client()
        self.login(client)
        self.assertEqual(client.post("/deconnexion", base_url=ORIGIN,
                         headers={"Origin": ORIGIN}).status_code, 303)
        self.assertEqual(client.get("/", base_url=ORIGIN).status_code, 303)

    def test_missing_session_key_retains_existing_access(self):
        client = self.make_client(APP_SESSION_SECRET="")
        self.assertIn("Basic", client.get("/", base_url=ORIGIN).headers["WWW-Authenticate"])
        self.assertEqual(client.get("/", base_url=ORIGIN, auth=("owner", PASSWORD)).status_code, 200)

    def test_missing_password_does_not_expose_manager(self):
        client = self.make_client(APP_PASSWORD="")
        self.assertEqual(client.get("/", base_url=ORIGIN).status_code, 503)

if __name__ == "__main__":
    unittest.main()
