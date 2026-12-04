#!/usr/bin/env python3
"""SlackSync Backend HTTP Server & Isolated REST API."""
from __future__ import annotations

import html
import http.cookies
import json
import mimetypes
import sys
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from slacksync import __version__
from slacksync.ai_engine import build_digest
from slacksync.config import READ_ONLY_SLACK_SCOPES, AppConfig, load_config
from slacksync.crypto import sign_session_token, verify_session_token
from slacksync.db import DatabaseManager, UserScopedRepo
from slacksync.demo_data import load_demo_workspace
from slacksync.slack_client import (
    SlackAuthError,
    build_authorize_url,
    exchange_oauth_code,
    revoke_token,
)
from slacksync.email_otp import (
    generate_otp_code,
    resolve_smtp_credentials,
    save_encrypted_smtp_settings,
    send_gmail_otp,
)
from slacksync.sync_service import run_slack_sync

SESSION_COOKIE = "slacksync_session"


class SlackSyncApp:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.db = DatabaseManager(config.db_path, config.secret_key)


class SlackSyncRequestHandler(BaseHTTPRequestHandler):
    server_version = f"SlackSync/{__version__}"

    @property
    def app(self) -> SlackSyncApp:
        return self.server.app  # type: ignore[attr-defined]

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress noisy access logs unless debugging
        pass

    def _send_json(
        self,
        status: int,
        payload: Any,
        headers: dict[str, str] | None = None,
    ) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def _send_redirect(self, location: str) -> None:
        self.send_response(HTTPStatus.FOUND)
        self.send_header("Location", location)
        self.end_headers()

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        if length > 2_000_000:
            raise ValueError("Payload too large.")
        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def _get_session(self) -> dict[str, Any] | None:
        cookie_hdr = self.headers.get("Cookie", "")
        if not cookie_hdr:
            return None
        jar = http.cookies.SimpleCookie()
        jar.load(cookie_hdr)
        if SESSION_COOKIE not in jar:
            return None
        signed_val = jar[SESSION_COOKIE].value
        session_id = verify_session_token(signed_val, self.app.config.secret_key)
        if not session_id:
            return None
        return self.app.db.get_session(session_id)

    def _require_auth(self, verify_csrf: bool = False) -> tuple[dict[str, Any], UserScopedRepo] | None:
        session = self._get_session()
        if not session:
            self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Authentication required."})
            return None
        if verify_csrf:
            sent_csrf = self.headers.get("X-CSRF-Token", "")
            if not sent_csrf or sent_csrf != session["csrf_token"]:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Invalid CSRF token."})
                return None
        repo = self.app.db.for_user(session["user_id"])
        return session, repo

    def _session_cookie_header(self, session_id: str, clear: bool = False, days: int = 1) -> str:
        if clear:
            return f"{SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"
        signed = sign_session_token(session_id, self.app.config.secret_key)
        max_age = max(1, int(days)) * 86400
        return f"{SESSION_COOKIE}={signed}; Path=/; HttpOnly; SameSite=Lax; Max-Age={max_age}"

    def _serve_static(self, root_dir: Path, rel_path: str) -> None:
        clean = rel_path.lstrip("/") or "index.html"
        target = (root_dir / clean).resolve()
        if not str(target).startswith(str(root_dir.resolve())) or not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found."})
            return
        mime, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    # ---- Routing ----
    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            return self._send_json(HTTPStatus.OK, {"ok": True, "version": __version__})

        if path == "/api/auth/me":
            session = self._get_session()
            if not session:
                return self._send_json(HTTPStatus.OK, {"authenticated": False})
            repo = self.app.db.for_user(session["user_id"])
            return self._send_json(
                HTTPStatus.OK,
                {
                    "authenticated": True,
                    "csrf_token": session["csrf_token"],
                    "user": repo.get_profile(),
                    "session": {
                        "remember_me": bool(session.get("remember_me")),
                        "session_days": session.get("session_days", 1),
                        "expires_at": session["expires_at"],
                    },
                },
            )

        if path == "/api/dashboard":
            auth = self._require_auth()
            if not auth:
                return
            session, repo = auth
            tasks = repo.list_tasks()
            summaries = repo.list_summaries()
            reminders = repo.list_reminders()
            documents = repo.list_documents()
            events = repo.list_calendar_events()
            categories = repo.list_categories()
            notifications = repo.list_notifications()
            digest = build_digest(summaries, tasks, reminders)
            return self._send_json(
                HTTPStatus.OK,
                {
                    "version": __version__,
                    "user": repo.get_profile(),
                    "session": {
                        "remember_me": bool(session.get("remember_me")),
                        "session_days": session.get("session_days", 1),
                        "expires_at": session["expires_at"],
                    },
                    "slack": repo.get_slack_connection_public(),
                    "capabilities": {
                        "slack_oauth_configured": self.app.config.slack_oauth_configured,
                        "gmail_smtp_configured": all(resolve_smtp_credentials(self.app.config)),
                        "openai_configured": self.app.config.openai_configured,
                        "openai_model": self.app.config.openai_model if self.app.config.openai_configured else "Local Extraction",
                        "read_only_scopes": list(READ_ONLY_SLACK_SCOPES),
                    },
                    "categories": categories,
                    "tasks": tasks,
                    "reminders": reminders,
                    "documents": documents,
                    "calendar_events": events,
                    "summaries": summaries,
                    "digest": digest,
                    "notifications": notifications,
                },
            )

        if path == "/api/slack/connect-url":
            auth = self._require_auth()
            if not auth:
                return
            session, _ = auth
            cfg = self.app.config
            if not cfg.slack_oauth_configured:
                return self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {
                        "error": "Slack OAuth credentials (SLACK_CLIENT_ID / SLACK_CLIENT_SECRET) are not configured in server environment variables.",
                        "scopes": list(READ_ONLY_SLACK_SCOPES),
                    },
                )
            state = self.app.db.create_oauth_state(session["user_id"])
            url = build_authorize_url(cfg.slack_client_id, cfg.slack_redirect_uri, state)
            return self._send_json(
                HTTPStatus.OK,
                {"url": url, "scopes": list(READ_ONLY_SLACK_SCOPES)},
            )

        if path == "/api/slack/callback":
            return self._handle_slack_callback(parsed.query)

        if path == "/api/tasks":
            auth = self._require_auth()
            if not auth:
                return
            _, repo = auth
            return self._send_json(HTTPStatus.OK, {"tasks": repo.list_tasks()})

        if path == "/api/reminders":
            auth = self._require_auth()
            if not auth:
                return
            _, repo = auth
            return self._send_json(HTTPStatus.OK, {"reminders": repo.list_reminders()})

        if path == "/api/documents":
            auth = self._require_auth()
            if not auth:
                return
            _, repo = auth
            return self._send_json(HTTPStatus.OK, {"documents": repo.list_documents()})

        if path == "/api/categories":
            auth = self._require_auth()
            if not auth:
                return
            _, repo = auth
            return self._send_json(HTTPStatus.OK, {"categories": repo.list_categories()})

        if path == "/api/calendar":
            auth = self._require_auth()
            if not auth:
                return
            _, repo = auth
            return self._send_json(HTTPStatus.OK, {"calendar_events": repo.list_calendar_events()})

        if path == "/api/updates/check":
            return self._handle_update_check()

        if path in ("/app", "/dashboard"):
            return self._serve_static(self.app.config.website_dir, "app.html")

        # Support legacy /website/* paths as aliases to unified web root
        if path.startswith("/website"):
            sub = path[len("/website"):].lstrip("/") or "index.html"
            return self._serve_static(self.app.config.website_dir, sub)

        # Serve Unified SlackSync Website & Web App from root /
        return self._serve_static(self.app.config.website_dir, path)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()
        except ValueError as exc:
            return self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except Exception:
            return self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON payload."})

        if path == "/api/auth/signup":
            try:
                user = self.app.db.create_user(
                    body.get("email", ""), body.get("name", ""), body.get("password", "")
                )
                repo = self.app.db.for_user(user["id"])
                if body.get("otp_email"):
                    user = repo.set_otp_email(body["otp_email"]) or user
            except ValueError as exc:
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            remember_me = bool(body.get("remember_me", False))
            session_id, csrf, session_days = self.app.db.create_session(user["id"], remember_me=remember_me)
            return self._send_json(
                HTTPStatus.CREATED,
                {
                    "authenticated": True,
                    "csrf_token": csrf,
                    "user": user,
                    "session_days": session_days,
                },
                headers={"Set-Cookie": self._session_cookie_header(session_id, days=session_days)},
            )

        if path == "/api/auth/login":
            user = self.app.db.authenticate_user(body.get("email", ""), body.get("password", ""))
            if not user:
                return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Invalid email or password."})

            remember_me = bool(body.get("remember_me", False))
            repo = self.app.db.for_user(user["id"])
            target_email = repo.get_effective_otp_email()
            otp_code = generate_otp_code()

            try:
                delivery = send_gmail_otp(
                    code=otp_code,
                    recipient_email=target_email,
                    user_name=user["name"],
                    config=self.app.config,
                )
            except Exception as exc:
                return self._send_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})

            challenge = self.app.db.create_otp_challenge(
                user_id=user["id"],
                otp_code=otp_code,
                remember_me=remember_me,
                delivery_mode=delivery["delivery_mode"],
                delivery_target=delivery["delivery_target"],
            )
            resp_payload: dict[str, Any] = {
                "requires_otp": True,
                "challenge_id": challenge["challenge_id"],
                "delivery_mode": delivery["delivery_mode"],
                "delivery_target": delivery["delivery_target"],
                "expires_in_seconds": challenge["expires_in_seconds"],
                "remember_me": remember_me,
            }
            if delivery.get("simulated_email_message"):
                resp_payload["simulated_email_message"] = delivery["simulated_email_message"]
                resp_payload["simulated_otp_code"] = otp_code
            return self._send_json(HTTPStatus.OK, resp_payload)

        if path == "/api/auth/verify-otp":
            challenge_id = str(body.get("challenge_id", "")).strip()
            otp_code = str(body.get("otp_code", "")).strip()
            if not challenge_id or not otp_code:
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Challenge ID and 6-digit Gmail OTP code are required."})
            try:
                verified = self.app.db.verify_otp_challenge(challenge_id, otp_code)
            except ValueError as exc:
                return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": str(exc)})

            repo = self.app.db.for_user(verified["user_id"])
            session_id, csrf, session_days = self.app.db.create_session(
                verified["user_id"], remember_me=verified["remember_me"]
            )
            return self._send_json(
                HTTPStatus.OK,
                {
                    "authenticated": True,
                    "csrf_token": csrf,
                    "user": repo.get_profile(),
                    "session_days": session_days,
                },
                headers={"Set-Cookie": self._session_cookie_header(session_id, days=session_days)},
            )

        if path == "/api/auth/resend-otp":
            challenge_id = str(body.get("challenge_id", "")).strip()
            meta = self.app.db.get_otp_challenge_meta(challenge_id)
            if not meta:
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": "No active OTP challenge found. Please log in again."})

            target_email = (meta.get("otp_email") or "").strip() or meta["email"]
            otp_code = generate_otp_code()
            try:
                delivery = send_gmail_otp(
                    code=otp_code,
                    recipient_email=target_email,
                    user_name=meta["name"],
                    config=self.app.config,
                )
            except Exception as exc:
                return self._send_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})

            challenge = self.app.db.create_otp_challenge(
                user_id=meta["user_id"],
                otp_code=otp_code,
                remember_me=bool(meta["remember_me"]),
                delivery_mode=delivery["delivery_mode"],
                delivery_target=delivery["delivery_target"],
            )
            resp_payload = {
                "requires_otp": True,
                "challenge_id": challenge["challenge_id"],
                "delivery_mode": delivery["delivery_mode"],
                "delivery_target": delivery["delivery_target"],
                "expires_in_seconds": challenge["expires_in_seconds"],
                "remember_me": bool(meta["remember_me"]),
            }
            if delivery.get("simulated_email_message"):
                resp_payload["simulated_email_message"] = delivery["simulated_email_message"]
                resp_payload["simulated_otp_code"] = otp_code
            return self._send_json(HTTPStatus.OK, resp_payload)

        if path == "/api/auth/logout":
            session = self._get_session()
            if session:
                self.app.db.revoke_session(session["session_id"])
            return self._send_json(
                HTTPStatus.OK,
                {"authenticated": False},
                headers={"Set-Cookie": self._session_cookie_header("", clear=True)},
            )

        # Authenticated CSRF-protected mutations
        auth = self._require_auth(verify_csrf=True)
        if not auth:
            return
        _, repo = auth

        if path == "/api/auth/logout-and-wipe":
            mode = str(body.get("mode", "full")).strip().lower()
            if mode not in ("full", "data_only"):
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid wipe mode."})
            token = repo.get_decrypted_slack_token()
            if token:
                revoke_token(token)
            repo.purge_all_synced_data()
            repo.revoke_all_user_sessions()
            if mode == "full":
                repo.delete_account_permanently()
            return self._send_json(
                HTTPStatus.OK,
                {"authenticated": False, "wiped": True, "mode": mode},
                headers={"Set-Cookie": self._session_cookie_header("", clear=True)},
            )

        if path == "/api/slack/sync":
            try:
                result = run_slack_sync(repo, self.app.config)
                return self._send_json(HTTPStatus.OK, result)
            except SlackAuthError as exc:
                return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": str(exc), "code": exc.code})
            except Exception as exc:
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

        if path == "/api/slack/disconnect":
            token = repo.get_decrypted_slack_token()
            if token:
                revoke_token(token)
            repo.disconnect_slack()
            repo.push_notification(
                "Slack Disconnected",
                "Your Slack OAuth token has been revoked and unlinked from SlackSync.",
                kind="info",
                link_section="settings",
            )
            return self._send_json(HTTPStatus.OK, {"connected": False})

        if path == "/api/demo/load":
            stats = load_demo_workspace(repo)
            return self._send_json(HTTPStatus.OK, {"loaded": True, **stats})

        if path == "/api/demo/clear":
            repo.clear_demo_data()
            return self._send_json(HTTPStatus.OK, {"cleared": True})

        if path == "/api/tasks":
            try:
                task = repo.create_task(body)
                return self._send_json(HTTPStatus.CREATED, {"task": task})
            except ValueError as exc:
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

        if path == "/api/reminders":
            try:
                rem = repo.create_reminder(body)
                return self._send_json(HTTPStatus.CREATED, {"reminder": rem})
            except ValueError as exc:
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

        if path == "/api/documents":
            if not body.get("name") or not body.get("url"):
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Document name and URL are required."})
            doc = repo.create_document(body)
            return self._send_json(HTTPStatus.CREATED, {"document": doc})

        if path == "/api/categories":
            try:
                cat = repo.create_category(
                    body.get("kind", "subject"), body.get("name", ""), body.get("color", "#6366f1")
                )
                return self._send_json(HTTPStatus.CREATED, {"category": cat})
            except ValueError as exc:
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

        if path == "/api/calendar":
            if not body.get("title") or not body.get("event_date"):
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Event title and date are required."})
            ev = repo.create_calendar_event(body)
            return self._send_json(HTTPStatus.CREATED, {"event": ev})

        if path == "/api/notifications/read":
            repo.mark_notifications_read()
            return self._send_json(HTTPStatus.OK, {"ok": True})

        if path == "/api/privacy/purge-data":
            repo.purge_all_synced_data()
            return self._send_json(HTTPStatus.OK, {"purged": True})

        if path == "/api/preferences/gmail-otp":
            try:
                updated_user = repo.get_profile()
                if "otp_email" in body:
                    updated_user = repo.set_otp_email(str(body.get("otp_email", "")))
                if body.get("gmail_smtp_user") and body.get("gmail_app_password"):
                    save_encrypted_smtp_settings(
                        self.app.config,
                        str(body.get("gmail_smtp_user", "")),
                        str(body.get("gmail_app_password", "")),
                    )
                elif body.get("clear_smtp"):
                    save_encrypted_smtp_settings(self.app.config, "", "")
            except ValueError as exc:
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

            delivery_info: dict[str, Any] = {}
            if body.get("send_test") and updated_user:
                try:
                    test_code = generate_otp_code()
                    delivery_info = send_gmail_otp(
                        code=test_code,
                        recipient_email=repo.get_effective_otp_email(),
                        user_name=updated_user["name"],
                        config=self.app.config,
                    )
                except Exception as exc:
                    return self._send_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return self._send_json(
                HTTPStatus.OK,
                {
                    "user": updated_user,
                    "gmail_smtp_configured": all(resolve_smtp_credentials(self.app.config)),
                    "delivery": delivery_info,
                },
            )

        return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Unknown API endpoint."})

    def do_PATCH(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        auth = self._require_auth(verify_csrf=True)
        if not auth:
            return
        _, repo = auth

        try:
            body = self._read_json_body()
        except Exception:
            return self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})

        if path == "/api/preferences":
            user = repo.update_preferences(body)
            return self._send_json(HTTPStatus.OK, {"user": user})

        if path.startswith("/api/tasks/"):
            task_id = path.split("/", 3)[-1]
            task = repo.update_task(task_id, body)
            if not task:
                return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Task not found."})
            return self._send_json(HTTPStatus.OK, {"task": task})

        if path.startswith("/api/reminders/"):
            rem_id = path.split("/", 3)[-1]
            try:
                rem = repo.update_reminder_status(rem_id, body.get("status", ""))
            except ValueError as exc:
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            if not rem:
                return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Reminder not found."})
            return self._send_json(HTTPStatus.OK, {"reminder": rem})

        return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Unknown API endpoint."})

    def do_DELETE(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        auth = self._require_auth(verify_csrf=True)
        if not auth:
            return
        session, repo = auth

        if path.startswith("/api/tasks/"):
            task_id = path.split("/", 3)[-1]
            if repo.delete_task(task_id):
                return self._send_json(HTTPStatus.OK, {"deleted": True})
            return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Task not found."})

        if path.startswith("/api/documents/"):
            doc_id = path.split("/", 3)[-1]
            if repo.delete_document(doc_id):
                return self._send_json(HTTPStatus.OK, {"deleted": True})
            return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Document not found."})

        if path.startswith("/api/categories/"):
            cat_id = path.split("/", 3)[-1]
            if repo.delete_category(cat_id):
                return self._send_json(HTTPStatus.OK, {"deleted": True})
            return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Category not found."})

        if path == "/api/account":
            token = repo.get_decrypted_slack_token()
            if token:
                revoke_token(token)
            self.app.db.revoke_session(session["session_id"])
            repo.delete_account_permanently()
            return self._send_json(
                HTTPStatus.OK,
                {"deleted": True},
                headers={"Set-Cookie": self._session_cookie_header("", clear=True)},
            )

        return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Unknown API endpoint."})

    def _handle_slack_callback(self, query_str: str) -> None:
        params = urllib.parse.parse_qs(query_str)
        if params.get("error"):
            err = html.escape(params["error"][0])
            return self._send_redirect(f"/app.html?slack_error={urllib.parse.quote(err)}")

        session = self._get_session()
        if not session:
            return self._send_redirect("/app.html?slack_error=Please+sign+in+before+connecting+Slack")

        state = (params.get("state") or [""])[0]
        code = (params.get("code") or [""])[0]
        if not state or not code or not self.app.db.consume_oauth_state(state, session["user_id"]):
            return self._send_redirect("/app.html?slack_error=Invalid+or+expired+OAuth+state")

        cfg = self.app.config
        try:
            oauth = exchange_oauth_code(
                cfg.slack_client_id, cfg.slack_client_secret, code, cfg.slack_redirect_uri
            )
            repo = self.app.db.for_user(session["user_id"])
            repo.save_slack_connection(
                team_id=oauth["team_id"],
                team_name=oauth["team_name"],
                slack_user_id=oauth["slack_user_id"],
                slack_user_name=oauth["slack_user_id"],
                scopes=oauth["scopes"],
                access_token=oauth["access_token"],
            )
            run_slack_sync(repo, cfg)
            return self._send_redirect("/app.html?slack_connected=1")
        except Exception as exc:
            return self._send_redirect(f"/app.html?slack_error={urllib.parse.quote(str(exc))}")

    def _handle_update_check(self) -> None:
        rel_file = self.app.config.releases_file
        if not rel_file.is_file():
            return self._send_json(
                HTTPStatus.OK,
                {
                    "current_version": __version__,
                    "latest_version": __version__,
                    "update_available": False,
                    "website_url": "/download.html",
                },
            )
        data = json.loads(rel_file.read_text(encoding="utf-8"))
        latest = data.get("latestVersion", __version__)
        return self._send_json(
            HTTPStatus.OK,
            {
                "current_version": __version__,
                "latest_version": latest,
                "update_available": latest != __version__,
                "release_date": data.get("releaseDate", ""),
                "release_notes": data.get("releaseNotes", []),
                "platforms": data.get("platforms", {}),
                "website_url": "/download.html",
            },
        )


def create_server(config: AppConfig | None = None) -> ThreadingHTTPServer:
    cfg = config or load_config()
    app = SlackSyncApp(cfg)
    httpd = ThreadingHTTPServer((cfg.host, cfg.port), SlackSyncRequestHandler)
    httpd.app = app  # type: ignore[attr-defined]
    return httpd


def main() -> int:
    cfg = load_config()
    httpd = create_server(cfg)
    print(f"SlackSync running at http://{cfg.host}:{cfg.port} (Read-Only OAuth Mode)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down SlackSync...")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
