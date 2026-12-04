"""Comprehensive Security, Isolation, AI Grounding, and End-to-End API Tests for SlackSync."""
from __future__ import annotations

import http.cookiejar
import json
import sys
import tempfile
import threading
import unittest
from unittest import mock
import urllib.error
import urllib.request
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from server import create_server  # noqa: E402
from slacksync.ai_engine import analyze_local_grounded  # noqa: E402
from slacksync.config import READ_ONLY_SLACK_SCOPES, load_config  # noqa: E402
from slacksync.crypto import (  # noqa: E402
    decrypt_secret,
    encrypt_secret,
    hash_password,
    sign_session_token,
    verify_password,
    verify_session_token,
)
from slacksync.db import DatabaseManager  # noqa: E402
from slacksync.demo_data import load_demo_workspace  # noqa: E402
from slacksync.email_otp import send_gmail_otp  # noqa: E402
from slacksync.slack_client import (  # noqa: E402
    SlackScopeViolationError,
    build_authorize_url,
    validate_read_only_scopes,
)


class CryptoAndScopeTests(unittest.TestCase):
    def test_password_hashing(self) -> None:
        h = hash_password("SecurePass123!")
        self.assertTrue(verify_password("SecurePass123!", h))
        self.assertFalse(verify_password("WrongPass!", h))

    def test_token_encryption_and_tamper_detection(self) -> None:
        key = b"0123456789abcdef0123456789abcdef"
        secret = "xoxp-123456-secret-slack-oauth-token"
        enc = encrypt_secret(secret, key)
        self.assertNotIn("xoxp-", enc)
        self.assertEqual(decrypt_secret(enc, key), secret)

        # Tamper with ciphertext
        parts = enc.split("$")
        tampered = "$".join([parts[0], parts[1], parts[2][:-2] + "AA", parts[3]])
        with self.assertRaises(ValueError):
            decrypt_secret(tampered, key)

    def test_session_signing(self) -> None:
        key = b"secret-key-bytes-for-testing-sessions"
        tok = sign_session_token("sess_abc", key)
        self.assertEqual(verify_session_token(tok, key), "sess_abc")
        self.assertIsNone(verify_session_token(tok + "tamper", key))

    def test_read_only_slack_scopes_strictly_enforced(self) -> None:
        valid = validate_read_only_scopes(READ_ONLY_SLACK_SCOPES)
        self.assertEqual(set(valid), set(READ_ONLY_SLACK_SCOPES))
        for bad_scope in ("chat:write", "files:write", "reactions:write", "channels:write", "incoming-webhook"):
            with self.assertRaises(SlackScopeViolationError):
                validate_read_only_scopes([bad_scope])
        url = build_authorize_url("cid_123", "http://127.0.0.1:8765/api/slack/callback", "st_xyz")
        self.assertNotIn("write", url)
        self.assertIn("channels%3Aread", url)


class IsolationAndGroundingTests(unittest.TestCase):
    def test_strict_user_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = DatabaseManager(Path(tmp) / "test.db", b"test-secret-key-32-bytes-minimum!!")
            u1 = db.create_user("alice@example.com", "Alice", "Password123!")
            u2 = db.create_user("bob@example.com", "Bob", "Password123!")

            r1 = db.for_user(u1["id"])
            r2 = db.for_user(u2["id"])

            r1.save_slack_connection("T1", "AliceTeam", "U1", "alice", ["channels:read"], "xoxp-alice-secret")
            t1 = r1.create_task({"title": "Alice Secret Task", "deadline": "2026-12-20"})
            load_demo_workspace(r1)

            # Bob must see ZERO of Alice's data or Slack connection
            self.assertFalse(r2.get_slack_connection_public()["connected"])
            self.assertEqual(r2.list_tasks(), [])
            self.assertEqual(r2.list_summaries(), [])
            self.assertEqual(r2.list_documents(), [])
            self.assertEqual(r2.list_reminders(), [])
            self.assertEqual(r2.list_calendar_events(), [])

            # Bob cannot update or delete Alice's task
            self.assertIsNone(r2.update_task(t1["id"], {"status": "Completed"}))
            self.assertFalse(r2.delete_task(t1["id"]))
            # Verify token never exposed in public connection object
            self.assertNotIn("encrypted_token", r1.get_slack_connection_public())
            self.assertNotIn("xoxp-alice-secret", json.dumps(r1.get_slack_connection_public()))

    def test_grounded_ai_extraction_never_invents_deadlines(self) -> None:
        cats = [{"kind": "subject", "name": "Computer Science"}]
        prompt_msg = (
            "We need to finalize the UI prototype, complete the backend API integration, "
            "and submit the project documentation before Friday's review."
        )
        res = analyze_local_grounded(prompt_msg, "#cs-capstone", "Prof", [], cats)
        self.assertEqual(res["title"], "Project Submission – Important Tasks")
        self.assertIn("Friday", res["deadlines"][0])
        self.assertTrue(len(res["bullets"]) >= 3)

        unclear_msg = "Let us discuss the research ideas sometime soon."
        res2 = analyze_local_grounded(unclear_msg, "#general", "Bob", [], cats)
        self.assertEqual(res2["deadlines"], ["Not specified"])
        self.assertEqual(res2["decisions"], ["Not specified"])


class EndToEndServerTests(unittest.TestCase):
    def test_full_http_api_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = load_config(data_dir_override=Path(tmp))
            # Override port to ephemeral 0
            cfg = type(cfg)(**{**cfg.__dict__, "port": 0})
            httpd = create_server(cfg)
            port = httpd.server_address[1]
            t = threading.Thread(target=httpd.serve_forever, daemon=True)
            t.start()

            try:
                jar = http.cookiejar.CookieJar()
                opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
                base = f"http://127.0.0.1:{port}"

                def call(method: str, path: str, body: dict | None = None, csrf: str = "") -> dict:
                    data = json.dumps(body).encode("utf-8") if body is not None else None
                    headers = {"Content-Type": "application/json"}
                    if csrf:
                        headers["X-CSRF-Token"] = csrf
                    req = urllib.request.Request(f"{base}{path}", data=data, method=method, headers=headers)
                    with opener.open(req, timeout=5) as resp:
                        return json.loads(resp.read().decode("utf-8"))

                # Health & Updates check & Unified Website HTML routes
                self.assertTrue(call("GET", "/api/health")["ok"])
                upd = call("GET", "/api/updates/check")
                self.assertEqual(upd["current_version"], "1.0.0")
                with opener.open(f"{base}/", timeout=5) as home_resp:
                    self.assertIn("Launch SlackSync Web App", home_resp.read().decode("utf-8"))
                with opener.open(f"{base}/app.html", timeout=5) as app_resp:
                    self.assertIn("SlackSync Web App", app_resp.read().decode("utf-8"))
                with opener.open(f"{base}/app", timeout=5) as alias_resp:
                    self.assertIn("SlackSync Web App", alias_resp.read().decode("utf-8"))

                # Signup
                signup = call("POST", "/api/auth/signup", {
                    "email": "student@slacksync.dev",
                    "name": "Student",
                    "password": "StrongPassword123",
                })
                csrf = signup["csrf_token"]
                self.assertTrue(signup["authenticated"])

                # CSRF block check
                req_no_csrf = urllib.request.Request(
                    f"{base}/api/tasks",
                    data=json.dumps({"title": "Blocked"}).encode("utf-8"),
                    method="POST",
                    headers={"Content-Type": "application/json"},
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    opener.open(req_no_csrf, timeout=5)
                self.assertEqual(ctx.exception.code, 403)

                # Create task, update, list dashboard
                created = call("POST", "/api/tasks", {
                    "title": "Complete Linear Algebra Sheet",
                    "bullets": ["Solve Q1-Q5"],
                    "category_kind": "subject",
                    "category_name": "Mathematics",
                    "deadline": "2026-12-10",
                    "priority": "High",
                }, csrf=csrf)
                task_id = created["task"]["id"]
                dash = call("GET", "/api/dashboard")
                self.assertEqual(len(dash["tasks"]), 1)
                self.assertTrue(len(dash["reminders"]) >= 1)
                self.assertTrue(len(dash["calendar_events"]) >= 1)

                # Load & clear demo data
                call("POST", "/api/demo/load", {}, csrf=csrf)
                dash_demo = call("GET", "/api/dashboard")
                self.assertTrue(any(x["is_demo"] for x in dash_demo["tasks"]))
                call("POST", "/api/demo/clear", {}, csrf=csrf)
                dash_after = call("GET", "/api/dashboard")
                self.assertFalse(any(x["is_demo"] for x in dash_after["tasks"]))
                self.assertEqual(len(dash_after["tasks"]), 1)

                # Logout, then verify every login requires Slack OTP & supports 2-month (60-day) persistence
                call("POST", "/api/auth/logout", {}, csrf=csrf)
                self.assertFalse(call("GET", "/api/auth/me")["authenticated"])

                login_step = call("POST", "/api/auth/login", {
                    "email": "student@slacksync.dev",
                    "password": "StrongPassword123",
                    "remember_me": True,
                })
                self.assertTrue(login_step["requires_otp"])
                self.assertIn("challenge_id", login_step)
                self.assertTrue(login_step["remember_me"])
                # Must NOT be authenticated before Slack OTP verification
                self.assertFalse(call("GET", "/api/auth/me")["authenticated"])

                # Wrong OTP must fail
                bad_otp_req = urllib.request.Request(
                    f"{base}/api/auth/verify-otp",
                    data=json.dumps({
                        "challenge_id": login_step["challenge_id"],
                        "otp_code": "999999" if login_step["simulated_otp_code"] != "999999" else "000000",
                    }).encode("utf-8"),
                    method="POST",
                    headers={"Content-Type": "application/json"},
                )
                with self.assertRaises(urllib.error.HTTPError) as otp_ctx:
                    opener.open(bad_otp_req, timeout=5)
                self.assertEqual(otp_ctx.exception.code, 401)

                # Correct OTP issues 60-day (2-month) session
                verified = call("POST", "/api/auth/verify-otp", {
                    "challenge_id": login_step["challenge_id"],
                    "otp_code": login_step["simulated_otp_code"],
                })
                self.assertTrue(verified["authenticated"])
                self.assertEqual(verified["session_days"], 60)
                csrf = verified["csrf_token"]
                me_60 = call("GET", "/api/auth/me")
                self.assertTrue(me_60["session"]["remember_me"])
                self.assertEqual(me_60["session"]["session_days"], 60)

                # Reject invalid OTP email and accept valid Gmail OTP email
                bad_em = urllib.request.Request(
                    f"{base}/api/preferences/gmail-otp",
                    data=json.dumps({"otp_email": "not-an-email"}).encode("utf-8"),
                    method="POST",
                    headers={"Content-Type": "application/json", "X-CSRF-Token": csrf},
                )
                with self.assertRaises(urllib.error.HTTPError) as em_ctx:
                    opener.open(bad_em, timeout=5)
                self.assertEqual(em_ctx.exception.code, 400)

                good_em = call("POST", "/api/preferences/gmail-otp", {
                    "otp_email": "nakshatra@gmail.com",
                }, csrf=csrf)
                self.assertEqual(good_em["user"]["otp_email"], "nakshatra@gmail.com")

                # Test logout-and-wipe (data_only first, then re-login and test full wipe)
                wipe_no_csrf = urllib.request.Request(
                    f"{base}/api/auth/logout-and-wipe",
                    data=json.dumps({"mode": "data_only"}).encode("utf-8"),
                    method="POST",
                    headers={"Content-Type": "application/json"},
                )
                with self.assertRaises(urllib.error.HTTPError) as w_ctx:
                    opener.open(wipe_no_csrf, timeout=5)
                self.assertEqual(w_ctx.exception.code, 403)

                wipe_data = call("POST", "/api/auth/logout-and-wipe", {"mode": "data_only"}, csrf=csrf)
                self.assertTrue(wipe_data["wiped"])
                self.assertFalse(call("GET", "/api/auth/me")["authenticated"])

                # Log back in via Gmail OTP -> verify workspace data was wiped, then do full wipe (account + data)
                relogin = call("POST", "/api/auth/login", {
                    "email": "student@slacksync.dev",
                    "password": "StrongPassword123",
                })
                reverified = call("POST", "/api/auth/verify-otp", {
                    "challenge_id": relogin["challenge_id"],
                    "otp_code": relogin["simulated_otp_code"],
                })
                csrf = reverified["csrf_token"]
                dash_clean = call("GET", "/api/dashboard")
                self.assertEqual(dash_clean["tasks"], [])
                self.assertEqual(dash_clean["reminders"], [])
                self.assertEqual(dash_clean["calendar_events"], [])

                wipe_full = call("POST", "/api/auth/logout-and-wipe", {"mode": "full"}, csrf=csrf)
                self.assertTrue(wipe_full["wiped"])
                self.assertFalse(call("GET", "/api/auth/me")["authenticated"])

                # Account must no longer exist
                dead_login = urllib.request.Request(
                    f"{base}/api/auth/login",
                    data=json.dumps({"email": "student@slacksync.dev", "password": "StrongPassword123"}).encode("utf-8"),
                    method="POST",
                    headers={"Content-Type": "application/json"},
                )
                with self.assertRaises(urllib.error.HTTPError) as dl_ctx:
                    opener.open(dead_login, timeout=5)
                self.assertEqual(dl_ctx.exception.code, 401)
            finally:
                httpd.shutdown()
                httpd.server_close()

    def test_gmail_smtp_otp_delivery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = load_config(data_dir_override=Path(tmp))
            cfg = type(cfg)(**{
                **cfg.__dict__,
                "gmail_smtp_user": "sender@gmail.com",
                "gmail_app_password": "abcdefghijklmnop",
                "smtp_host": "smtp.gmail.com",
                "smtp_port": 465,
            })
            with mock.patch("smtplib.SMTP_SSL") as smtp_cls:
                instance = smtp_cls.return_value.__enter__.return_value
                res = send_gmail_otp("482913", "user@gmail.com", "User", cfg)
                self.assertEqual(res["delivery_mode"], "gmail_smtp")
                smtp_cls.assert_called_once()
                instance.login.assert_called_once_with("sender@gmail.com", "abcdefghijklmnop")
                instance.send_message.assert_called_once()
                sent_msg = instance.send_message.call_args[0][0]
                self.assertEqual(sent_msg["To"], "user@gmail.com")
                self.assertIn("482913", sent_msg["Subject"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
