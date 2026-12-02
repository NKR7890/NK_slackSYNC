"""Strictly Read-Only Slack OAuth 2.0 & Web API Reader.

CRITICAL PRIVACY & READ-ONLY POLICY:
This module ONLY implements read operations (`auth.test`, `auth.revoke`,
`conversations.list`, `conversations.history`, `conversations.replies`,
`users.list`, `team.info`, `chat.getPermalink`).
Message-sending, replying, reacting, editing, deleting, or file-sharing
endpoints do NOT exist in this codebase.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

from .config import FORBIDDEN_SLACK_WRITE_PREFIXES, READ_ONLY_SLACK_SCOPES

SLACK_API_BASE = "https://slack.com/api"
SLACK_AUTHORIZE_URL = "https://slack.com/oauth/v2/authorize"

AUTH_EXPIRED_ERRORS = {
    "invalid_auth",
    "token_revoked",
    "token_expired",
    "account_inactive",
    "not_authed",
}

URL_REGEX = re.compile(r"<(https?://[^|>]+)(?:\|([^>]+))?>|(?<![<\"'])(https?://[^\s>]+)")


class SlackAuthError(RuntimeError):
    """Raised when a Slack OAuth token is expired, revoked, or invalid."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class SlackScopeViolationError(ValueError):
    """Raised if any non-read-only Slack scope is ever passed."""


def validate_read_only_scopes(scopes: list[str] | tuple[str, ...]) -> list[str]:
    allowed = set(READ_ONLY_SLACK_SCOPES)
    clean: list[str] = []
    for raw in scopes:
        scope = raw.strip()
        if not scope:
            continue
        if any(scope.startswith(prefix) for prefix in FORBIDDEN_SLACK_WRITE_PREFIXES) or scope not in allowed:
            raise SlackScopeViolationError(
                f"Forbidden Slack scope '{scope}'. SlackSync strictly permits read-only scopes only."
            )
        clean.append(scope)
    return clean


def build_authorize_url(client_id: str, redirect_uri: str, state: str) -> str:
    scopes = validate_read_only_scopes(READ_ONLY_SLACK_SCOPES)
    params = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "user_scope": ",".join(scopes),
            "redirect_uri": redirect_uri,
            "state": state,
        }
    )
    return f"{SLACK_AUTHORIZE_URL}?{params}"


def _slack_api_get(endpoint: str, token: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    query = urllib.parse.urlencode(params or {})
    url = f"{SLACK_API_BASE}/{endpoint}" + (f"?{query}" if query else "")
    req = urllib.request.Request(
        url,
        method="GET",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "SlackSync-ReadOnly/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Slack HTTP {exc.code} calling {endpoint}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error contacting Slack: {exc.reason}") from exc

    if not payload.get("ok"):
        err_code = payload.get("error", "unknown_slack_error")
        if err_code in AUTH_EXPIRED_ERRORS:
            raise SlackAuthError(
                err_code,
                f"Slack authorization is no longer valid ({err_code}). Please reconnect Slack.",
            )
        raise RuntimeError(f"Slack API error ({endpoint}): {err_code}")
    return payload


def exchange_oauth_code(
    client_id: str, client_secret: str, code: str, redirect_uri: str
) -> dict[str, Any]:
    body = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
            "redirect_uri": redirect_uri,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{SLACK_API_BASE}/oauth.v2.access",
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "User-Agent": "SlackSync-ReadOnly/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    if not payload.get("ok"):
        raise RuntimeError(f"Slack OAuth exchange failed: {payload.get('error', 'unknown_error')}")

    authed_user = payload.get("authed_user") or {}
    access_token = authed_user.get("access_token") or payload.get("access_token", "")
    raw_scopes = (authed_user.get("scope") or payload.get("scope") or "").split(",")
    validated_scopes = validate_read_only_scopes(raw_scopes)

    if not access_token:
        raise RuntimeError("Slack did not return a user access token.")

    team = payload.get("team") or {}
    return {
        "access_token": access_token,
        "scopes": validated_scopes,
        "team_id": team.get("id", "unknown"),
        "team_name": team.get("name", "Slack Workspace"),
        "slack_user_id": authed_user.get("id", "unknown"),
    }


def revoke_token(token: str) -> bool:
    if not token:
        return True
    try:
        _slack_api_get("auth.revoke", token)
        return True
    except Exception:
        return False


def classify_file_type(filename: str, mimetype: str = "", url: str = "") -> str:
    lower_name = filename.lower()
    lower_url = url.lower()
    lower_mime = mimetype.lower()
    if "docs.google.com/document" in lower_url:
        return "Google Docs"
    if "docs.google.com/spreadsheets" in lower_url:
        return "Excel / Sheet"
    if "docs.google.com/presentation" in lower_url:
        return "PowerPoint / Slides"
    if "drive.google.com" in lower_url:
        return "Google Drive"
    if lower_name.endswith(".pdf") or "pdf" in lower_mime:
        return "PDF"
    if lower_name.endswith((".doc", ".docx")) or "word" in lower_mime:
        return "Word Document"
    if lower_name.endswith((".xls", ".xlsx", ".csv")) or "spreadsheet" in lower_mime or "excel" in lower_mime:
        return "Excel File"
    if lower_name.endswith((".ppt", ".pptx")) or "presentation" in lower_mime or "powerpoint" in lower_mime:
        return "PowerPoint"
    if lower_name.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")) or lower_mime.startswith("image/"):
        return "Image"
    if url:
        return "Website Link"
    return "Slack Attachment"


def extract_links_from_text(text: str) -> list[dict[str, str]]:
    links: list[dict[str, str]] = []
    seen: set[str] = set()
    for match in URL_REGEX.finditer(text or ""):
        url = match.group(1) or match.group(3) or ""
        label = match.group(2) or url
        if url and url not in seen:
            seen.add(url)
            links.append(
                {
                    "url": url,
                    "name": label[:120],
                    "file_type": classify_file_type(label, url=url),
                }
            )
    return links


def clean_slack_text(text: str, user_map: dict[str, str]) -> str:
    if not text:
        return ""
    def _replace_user(m: re.Match[str]) -> str:
        uid = m.group(1)
        return f"@{user_map.get(uid, uid)}"

    cleaned = re.sub(r"<@([A-Z0-9]+)>", _replace_user, text)
    cleaned = re.sub(r"<(https?://[^|>]+)\|([^>]+)>", r"\2 (\1)", cleaned)
    cleaned = re.sub(r"<(https?://[^>]+)>", r"\1", cleaned)
    return cleaned.strip()


def fetch_workspace_snapshot(token: str, max_channels: int = 15, messages_per_channel: int = 20) -> dict[str, Any]:
    """Read authorized Slack workspace channels, messages, files, and permalinks."""
    auth_info = _slack_api_get("auth.test", token)
    team_name = auth_info.get("team", "Slack Workspace")
    team_id = auth_info.get("team_id", "")
    slack_user_name = auth_info.get("user", "You")

    user_map: dict[str, str] = {}
    try:
        users_resp = _slack_api_get("users.list", token, {"limit": 200})
        for member in users_resp.get("members", []):
            profile = member.get("profile") or {}
            display = profile.get("display_name") or profile.get("real_name") or member.get("name") or member.get("id")
            if member.get("id"):
                user_map[member["id"]] = display
    except SlackAuthError:
        raise
    except Exception:
        pass

    convs_resp = _slack_api_get(
        "conversations.list",
        token,
        {
            "types": "public_channel,private_channel,mpim,im",
            "exclude_archived": "true",
            "limit": 100,
        },
    )
    channels = [
        ch for ch in convs_resp.get("channels", [])
        if ch.get("is_member") or ch.get("is_im") or ch.get("is_mpim")
    ][:max_channels]

    items: list[dict[str, Any]] = []
    for ch in channels:
        ch_id = ch["id"]
        if ch.get("is_im") and ch.get("user"):
            ch_name = f"DM: {user_map.get(ch['user'], ch['user'])}"
        else:
            ch_name = f"#{ch.get('name', ch_id)}"

        try:
            hist = _slack_api_get(
                "conversations.history",
                token,
                {"channel": ch_id, "limit": messages_per_channel},
            )
        except SlackAuthError:
            raise
        except Exception:
            continue

        for msg in hist.get("messages", []):
            if msg.get("subtype") in {"channel_join", "channel_leave"}:
                continue
            raw_text = msg.get("text") or ""
            files = msg.get("files") or []
            if not raw_text.strip() and not files:
                continue

            ts_val = msg.get("ts", "0")
            try:
                dt = datetime.fromtimestamp(float(ts_val), tz=timezone.utc)
                msg_date = dt.date().isoformat()
            except Exception:
                msg_date = datetime.now(timezone.utc).date().isoformat()

            sender_id = msg.get("user") or msg.get("bot_id") or "Member"
            sender_name = user_map.get(sender_id, sender_id)
            cleaned_text = clean_slack_text(raw_text, user_map)

            permalink = f"https://slack.com/app_redirect?channel={ch_id}&message_ts={ts_val}"
            try:
                perm_resp = _slack_api_get(
                    "chat.getPermalink", token, {"channel": ch_id, "message_ts": ts_val}
                )
                if perm_resp.get("permalink"):
                    permalink = perm_resp["permalink"]
            except Exception:
                pass

            attachments: list[dict[str, str]] = []
            for f in files:
                f_url = f.get("url_private") or f.get("permalink") or permalink
                f_name = f.get("title") or f.get("name") or "Slack File"
                attachments.append(
                    {
                        "name": f_name,
                        "url": f_url,
                        "file_type": classify_file_type(f_name, f.get("mimetype", ""), f_url),
                    }
                )
            for lnk in extract_links_from_text(raw_text):
                attachments.append(lnk)

            items.append(
                {
                    "channel_id": ch_id,
                    "channel_name": ch_name,
                    "message_ts": ts_val,
                    "thread_ts": msg.get("thread_ts", ""),
                    "sender_name": sender_name,
                    "raw_text": cleaned_text or f"Shared {len(attachments)} file(s) in {ch_name}",
                    "slack_permalink": permalink,
                    "message_date": msg_date,
                    "attachments": attachments,
                }
            )

    return {
        "team_id": team_id,
        "team_name": team_name,
        "slack_user_name": slack_user_name,
        "messages": items,
    }
