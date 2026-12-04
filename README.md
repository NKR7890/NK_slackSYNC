# SlackSync — Official Website, Backend & Desktop Application

SlackSync is a strictly read-only, AI-powered personal productivity workspace that sits on top of Slack — converting complex conversations into plain-English summaries, smart tasks, automatic deadline reminders, a 4-view calendar, subject/club categorization, and a centralized document/link hub.

## Deliverables Structure

- **`website/`** — **Deliverable 1: Official Website & Software Download Center**
  - `index.html`, `download.html`, `getting-started.html`, `features.html`, `privacy.html`, `support.html`
  - `downloads/releases.json` & `downloads/RELEASE_NOTES.md`
  - `downloads/SlackSync-1.0.0-macOS.dmg` (Verified macOS Disk Image; Windows & Linux marked *Coming Soon* until built & tested in their OS environments)
- **`backend/`** — **Private, User-Isolated Python 3 + SQLite Backend**
  - `server.py` — Threaded HTTP server + CSRF-protected REST API
  - `slacksync/crypto.py` — PBKDF2-HMAC-SHA256 passwords, AEAD Encrypt-then-MAC Slack token encryption at rest, HMAC-signed HttpOnly sessions
  - `slacksync/db.py` — Strict `UserScopedRepo` database isolation (`WHERE user_id = ?`)
  - `slacksync/slack_client.py` — Strictly read-only Slack OAuth 2.0 & Web API reader (write scopes blocked)
  - `slacksync/ai_engine.py` — OpenAI JSON summarizer + grounded local extraction (`Not specified` when unclear)
  - `slacksync/demo_data.py` — Explicit, clearly labeled `DEMO DATA` loader
- **`desktop/`** — **Deliverable 2: Desktop Application UI**
  - 7-step First-Time Onboarding Wizard, Overview, My Tasks, 4-view Calendar, Subjects, My Clubs, Documents, AI Summary, Reminders, Privacy & Settings
- **`build/`** — **macOS Native App Wrapper & `.dmg` Packager**
  - `macos/SlackSyncMain.swift` — Cocoa + `WKWebView` native macOS desktop shell launching the embedded backend cleanly
  - `package_macos.sh` — Reproducible build, `codesign`, `hdiutil` `.dmg` creation & verification script
- **`tests/test_slacksync.py`** — Security, isolation, read-only scope, AI grounding, and live HTTP API tests

## Running the Unified Website & Web App

### 1. Full-Stack Website + Backend (Live Slack OAuth, SQLite Isolation & AI)
```bash
cd backend
cp .env.example .env   # Add SLACK_CLIENT_ID, SLACK_CLIENT_SECRET, OPENAI_API_KEY (optional)
python3 server.py
# Official Website Home: http://127.0.0.1:8765/
# Live Web App Dashboard: http://127.0.0.1:8765/app.html
```

### 2. Static Website Preview (GitHub Pages / `http.server`)
```bash
python3 -m http.server 8080
# Open http://127.0.0.1:8080/ -> automatically loads website/index.html & interactive web app preview
```

### 3. Install & Launch Desktop App on macOS
Open `website/downloads/SlackSync-1.0.0-macOS.dmg` and drag **SlackSync.app** into **Applications**.

### 4. Run Tests
```bash
python3 -m unittest discover -s tests -v
```
