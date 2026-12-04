"""Gmail SMTP Login OTP Delivery Engine (SSL/STARTTLS + Encrypted Local Config)."""
from __future__ import annotations

import json
import os
import re
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from .config import AppConfig
from .crypto import decrypt_secret, encrypt_secret

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def generate_otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def validate_otp_email(email: str) -> str:
    clean = (email or "").strip().lower()
    if not clean:
        return ""
    if not EMAIL_RE.match(clean) or len(clean) > 254:
        raise ValueError("Please enter a valid Gmail / email address for login OTPs.")
    return clean


def mask_email(email: str) -> str:
    if "@" not in email:
        return email
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "*"
    else:
        masked_local = local[0] + ("*" * min(5, len(local) - 2)) + local[-1]
    return f"{masked_local}@{domain}"


def save_encrypted_smtp_settings(
    config: AppConfig, smtp_user: str, app_password: str
) -> None:
    clean_user = validate_otp_email(smtp_user)
    clean_pw = (app_password or "").replace(" ", "").strip()
    smtp_file = config.data_dir / ".gmail_smtp.enc"
    if not clean_user or not clean_pw:
        if smtp_file.exists():
            smtp_file.unlink()
        return
    payload = json.dumps({"user": clean_user, "app_password": clean_pw})
    smtp_file.write_text(encrypt_secret(payload, config.secret_key), encoding="utf-8")
    try:
        os.chmod(smtp_file, 0o600)
    except OSError:
        pass


def resolve_smtp_credentials(config: AppConfig) -> tuple[str, str]:
    if config.gmail_smtp_user and config.gmail_app_password:
        return config.gmail_smtp_user, config.gmail_app_password
    smtp_file = config.data_dir / ".gmail_smtp.enc"
    if smtp_file.is_file():
        try:
            raw = decrypt_secret(smtp_file.read_text(encoding="utf-8").strip(), config.secret_key)
            data = json.loads(raw)
            return str(data.get("user", "")), str(data.get("app_password", ""))
        except Exception:
            pass
    return "", ""


def send_gmail_otp(
    code: str,
    recipient_email: str,
    user_name: str,
    config: AppConfig,
) -> dict[str, Any]:
    """Send a 6-digit login OTP to the user's Gmail account on every login."""
    target = validate_otp_email(recipient_email)
    masked = mask_email(target)
    smtp_user, smtp_password = resolve_smtp_credentials(config)

    plain_body = (
        f"Hi {user_name},\n\n"
        f"Your SlackSync login verification code (OTP) is: {code}\n\n"
        f"This code expires in 5 minutes. Never share it with anyone.\n"
        f"If you did not try to log in, you can safely ignore this email.\n\n"
        f"— SlackSync Security"
    )

    html_body = f"""
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background:#060608; color:#f8fafc; padding:28px; border-radius:12px; border:1px solid #e50914; max-width:520px;">
      <div style="font-size:13px; letter-spacing:2px; text-transform:uppercase; color:#00f0ff; font-weight:700;">SlackSync // Login Verification</div>
      <h2 style="margin:10px 0 8px; color:#ffffff;">Your 6-Digit Gmail OTP</h2>
      <p style="color:#94a3b8; font-size:14px;">Hi {user_name}, enter this verification code to finish signing in to your private SlackSync workspace:</p>
      <div style="margin:20px 0; padding:16px; text-align:center; background:#0f1017; border:1px solid rgba(229,9,20,0.5); border-radius:8px; font-family:monospace; font-size:30px; font-weight:800; letter-spacing:8px; color:#ff2a4b;">
        {code}
      </div>
      <p style="color:#94a3b8; font-size:12px;">Expires in <strong>5 minutes</strong>. Never share this code with anyone.</p>
    </div>
    """

    if smtp_user and smtp_password:
        msg = EmailMessage()
        msg["Subject"] = f"SlackSync Login OTP: {code}"
        msg["From"] = f"SlackSync Security <{smtp_user}>"
        msg["To"] = target
        msg.set_content(plain_body)
        msg.add_alternative(html_body, subtype="html")

        context = ssl.create_default_context()
        try:
            if config.smtp_port == 465:
                with smtplib.SMTP_SSL(config.smtp_host, config.smtp_port, context=context, timeout=15) as server:
                    server.login(smtp_user, smtp_password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(config.smtp_host, config.smtp_port, timeout=15) as server:
                    server.starttls(context=context)
                    server.login(smtp_user, smtp_password)
                    server.send_message(msg)
            return {
                "delivery_mode": "gmail_smtp",
                "delivery_target": f"Gmail ({masked})",
                "sent": True,
            }
        except Exception as exc:
            raise RuntimeError(f"Failed to send Gmail OTP via {config.smtp_host}: {exc}") from exc

    # Transparent local simulator when Gmail SMTP credentials are not configured yet
    return {
        "delivery_mode": "gmail_simulator",
        "delivery_target": f"Gmail OTP Simulator ({masked})",
        "sent": True,
        "simulated_email_message": (
            f"To: {target}\n"
            f"Subject: SlackSync Login OTP: {code}\n\n"
            f"Your 6-digit Gmail OTP code is: {code} (valid for 5 minutes)."
        ),
    }
