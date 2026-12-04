"""Server-side configuration & strict read-only Slack scope policy."""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

# Strictly read-only Slack user scopes — NO write scopes permitted anywhere.
READ_ONLY_SLACK_SCOPES: tuple[str, ...] = (
    "channels:read",
    "channels:history",
    "groups:read",
    "groups:history",
    "im:read",
    "im:history",
    "mpim:read",
    "mpim:history",
    "files:read",
    "users:read",
    "team:read",
)

FORBIDDEN_SLACK_WRITE_PREFIXES: tuple[str, ...] = (
    "chat:write",
    "files:write",
    "reactions:write",
    "channels:write",
    "channels:manage",
    "groups:write",
    "im:write",
    "mpim:write",
    "users:write",
    "admin",
    "incoming-webhook",
    "commands",
)


def _load_env_file(env_path: Path) -> None:
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _resolve_secret_key(base_dir: Path) -> bytes:
    env_key = os.environ.get("SLACKSYNC_SECRET_KEY", "").strip()
    if env_key:
        return env_key.encode("utf-8")
    secret_file = base_dir / ".runtime_secret"
    if secret_file.is_file():
        existing = secret_file.read_text(encoding="utf-8").strip()
        if len(existing) >= 32:
            return existing.encode("utf-8")
    generated = secrets.token_hex(32)
    secret_file.write_text(generated, encoding="utf-8")
    try:
        os.chmod(secret_file, 0o600)
    except OSError:
        pass
    return generated.encode("utf-8")


@dataclass(frozen=True)
class AppConfig:
    base_dir: Path
    data_dir: Path
    db_path: Path
    desktop_dir: Path
    website_dir: Path
    releases_file: Path
    host: str
    port: int
    secret_key: bytes
    slack_client_id: str
    slack_client_secret: str
    slack_redirect_uri: str
    gmail_smtp_user: str
    gmail_app_password: str
    smtp_host: str
    smtp_port: int
    openai_api_key: str
    openai_base_url: str
    openai_model: str

    @property
    def slack_oauth_configured(self) -> bool:
        return bool(self.slack_client_id and self.slack_client_secret)

    @property
    def openai_configured(self) -> bool:
        return bool(self.openai_api_key)


def load_config(data_dir_override: Path | None = None) -> AppConfig:
    backend_dir = Path(__file__).resolve().parent.parent
    project_root = backend_dir.parent

    _load_env_file(backend_dir / ".env")
    home_data_dir = Path(os.environ.get("SLACKSYNC_DATA_DIR", str(Path.home() / ".slacksync")))
    data_dir = data_dir_override or (
        backend_dir / "data" if (backend_dir / "data").exists() else home_data_dir
    )
    data_dir.mkdir(parents=True, exist_ok=True)
    _load_env_file(data_dir / ".env")

    port = int(os.environ.get("PORT", "8765"))
    host = os.environ.get("SLACKSYNC_HOST", "127.0.0.1")
    secret_key = _resolve_secret_key(data_dir)

    desktop_dir = Path(os.environ.get("SLACKSYNC_DESKTOP_DIR", str(project_root / "desktop")))
    website_dir = Path(os.environ.get("SLACKSYNC_WEBSITE_DIR", str(project_root / "website")))
    releases_rel = os.environ.get("SLACKSYNC_RELEASES_FILE", str(website_dir / "downloads" / "releases.json"))
    releases_file = Path(releases_rel)
    if not releases_file.is_absolute():
        releases_file = (backend_dir / releases_rel).resolve()

    return AppConfig(
        base_dir=backend_dir,
        data_dir=data_dir,
        db_path=data_dir / "slacksync.db",
        desktop_dir=desktop_dir,
        website_dir=website_dir,
        releases_file=releases_file,
        host=host,
        port=port,
        secret_key=secret_key,
        slack_client_id=os.environ.get("SLACK_CLIENT_ID", "").strip(),
        slack_client_secret=os.environ.get("SLACK_CLIENT_SECRET", "").strip(),
        slack_redirect_uri=os.environ.get(
            "SLACK_REDIRECT_URI", f"http://{host}:{port}/api/slack/callback"
        ).strip(),
        gmail_smtp_user=os.environ.get("GMAIL_SMTP_USER", "").strip(),
        gmail_app_password=os.environ.get("GMAIL_APP_PASSWORD", "").replace(" ", "").strip(),
        smtp_host=os.environ.get("SMTP_HOST", "smtp.gmail.com").strip(),
        smtp_port=int(os.environ.get("SMTP_PORT", "465")),
        openai_api_key=os.environ.get("OPENAI_API_KEY", "").strip(),
        openai_base_url=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
        openai_model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip(),
    )
