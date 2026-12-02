# SlackSync Release Notes

## v1.0.0 — Initial Stable Release (2026-12-03)

### Highlights
- **Read-Only Slack OAuth 2.0**: Connects strictly with read-only Slack scopes (`channels:read`, `channels:history`, `groups:read`, `groups:history`, `im:read`, `im:history`, `mpim:read`, `mpim:history`, `files:read`, `users:read`, `team:read`). Write operations are structurally absent.
- **AI Message Understanding**: Converts complex Slack threads into plain-English summaries, point-wise tasks, decisions, explicit deadlines (`Not specified` when absent), announcements, and linked documents.
- **Smart Task & Reminder Engine**: Automatic task detection, priority levels, overdue tracking, daily/weekly digests, and customizable reminders (1 day, 3 days, 1 week before).
- **Interactive Calendar**: Daily, Weekly, Monthly, and Agenda views with color-coded deadlines, meetings, assignments, club events, and personal reminders.
- **Subject & Club Organization**: Built-in academic subjects & student clubs with custom category creation.
- **Privacy & Isolation**: Per-user isolated SQLite workspace, PBKDF2-HMAC-SHA256 password hashing, AEAD-encrypted token storage at rest, and one-click Slack disconnect + full data purge.
