"""Slack Login OTP Delivery Engine (Webhook / Dedicated OTP Bot DM / Grounded Simulator)."""
from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .config import AppConfig


def generate_otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def validate_slack_webhook_url(url: str) -> str:
    clean = (url or "").strip()
    if not clean:
        return ""
    parsed = urllib.parse.urlparse(clean)
    if parsed.scheme != "https" or parsed.netloc.lower() != "hooks.slack.com" or not parsed.path.startswith("/services/"):
        raise ValueError("Slack OTP Webhook URL must start with https://hooks.slack.com/services/...")
    return clean


def send_slack_otp(
    code: str,
    user_email: str,
    user_name: str,
    slack_user_id: str,
    user_webhook_url: str | None,
    config: AppConfig,
) -> dict[str, Any]:
    """Deliver a 6-digit login verification code via Slack."""
    message_text = (
        f"🔐 *SlackSync Login Verification (OTP)*\n"
        f"Account: `{user_email}` ({user_name})\n"
        f"Your 6-digit Slack OTP code is: *{code}*\n"
        f"Valid for 5 minutes. Do not share this code."
    )

    webhook = (user_webhook_url or "").strip() or config.slack_otp_webhook_url
    if webhook:
        req = urllib.request.Request(
            webhook,
            data=json.dumps({"text": message_text}).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json", "User-Agent": "SlackSync-OTP/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                resp.read()
            return {
                "delivery_mode": "slack_webhook",
                "delivery_target": "Slack OTP Webhook Channel",
                "sent": True,
            }
        except (urllib.error.URLError, urllib.error.HTTPError) as exc:
            raise RuntimeError(f"Failed to send OTP to Slack Webhook: {exc}") from exc

    if config.slack_otp_bot_token and slack_user_id:
        req = urllib.request.Request(
            "https://slack.com/api/chat.postMessage",
            data=json.dumps({"channel": slack_user_id, "text": message_text}).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {config.slack_otp_bot_token}",
                "Content-Type": "application/json; charset=utf-8",
            },
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if payload.get("ok"):
            return {
                "delivery_mode": "slack_dm",
                "delivery_target": f"Slack DM ({slack_user_id})",
                "sent": True,
            }
        raise RuntimeError(f"Slack OTP Bot error: {payload.get('error', 'unknown_error')}")

    # Transparent local simulator when no Slack OTP webhook/bot is configured yet
    return {
        "delivery_mode": "slack_simulator",
        "delivery_target": "Slack OTP Simulator (configure Slack Webhook in Settings for live Slack DM/channel delivery)",
        "sent": True,
        "simulated_slack_message": message_text,
    }
