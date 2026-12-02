"""Grounded AI Message Understanding & Task Extraction Engine.

Supports:
1. OpenAI Chat Completions (JSON mode) when OPENAI_API_KEY is configured.
2. Deterministic Local Extraction fallback when no API key is configured.

Strict anti-hallucination rule: Never invent deadlines or assignees.
If unclear or absent in source text, mark explicitly as "Not specified".
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from datetime import date, timedelta
from typing import Any

from .config import AppConfig

WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

CATEGORY_KEYWORDS: list[tuple[str, str, tuple[str, ...]]] = [
    ("subject", "Mathematics", ("math", "calculus", "algebra", "discrete", "set theory", "matrices", "probability")),
    ("subject", "Programming", ("python", "javascript", "java", "c++", "code", "programming", "lab sheet")),
    ("subject", "Data Structures", ("dsa", "tree", "graph", "linked list", "algorithm", "sorting", "heap")),
    ("subject", "Computer Science", ("api", "backend", "frontend", "ui prototype", "database", "os", "software", "capstone")),
    ("subject", "Electronics", ("circuit", "arduino", "sensor", "pcb", "voltage", "microcontroller", "fpga")),
    ("club", "Robotics Club", ("robotics", "robot", "servo", "lidar", "ros", "chassis", "drone")),
    ("club", "Coding Club", ("coding club", "hackathon", "leetcode", "cp ", "competitive programming")),
    ("club", "Gaming Club", ("gaming", "esports", "unity", "unreal", "game jam")),
    ("club", "Technical Club", ("tech fest", "workshop", "seminar", "technical club", "demo day")),
    ("club", "Cultural Club", ("cultural", "fest", "music", "dance", "audition")),
]


def _resolve_relative_weekday(target_weekday: int, ref_date: date) -> str:
    days_ahead = (target_weekday - ref_date.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return (ref_date + timedelta(days=days_ahead)).isoformat()


def _extract_explicit_deadline(text: str, ref_date: date) -> tuple[str, str]:
    """Return (iso_date_or_empty, human_label) only when explicitly stated."""
    lower = text.lower()
    iso_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", text)
    if iso_match:
        d = iso_match.group(1)
        return d, d

    if "today" in lower or "eod" in lower:
        return ref_date.isoformat(), "Today"
    if "tomorrow" in lower:
        d = (ref_date + timedelta(days=1)).isoformat()
        return d, "Tomorrow"

    for day_name, wd_idx in WEEKDAYS.items():
        if re.search(rf"\b{day_name}(?:'s)?\b", lower):
            return _resolve_relative_weekday(wd_idx, ref_date), day_name.capitalize()

    month_match = re.search(
        r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+(\d{1,2})\b",
        lower,
    )
    if month_match:
        months = {
            "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
            "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
        }
        m_num = months[month_match.group(1)[:3]]
        day_num = int(month_match.group(2))
        try:
            candidate = date(ref_date.year, m_num, day_num)
            if candidate < ref_date - timedelta(days=30):
                candidate = date(ref_date.year + 1, m_num, day_num)
            return candidate.isoformat(), month_match.group(0).title()
        except ValueError:
            pass

    return "", "Not specified"


def _suggest_category(text: str, channel_name: str, categories: list[dict[str, Any]]) -> tuple[str, str]:
    haystack = f"{channel_name} {text}".lower()
    for cat in categories:
        if cat["name"].lower() in haystack:
            return cat["kind"], cat["name"]
    for kind, name, keywords in CATEGORY_KEYWORDS:
        if any(kw in haystack for kw in keywords):
            return kind, name
    return "subject", "Computer Science" if "project" in haystack else "General"


def analyze_local_grounded(
    text: str,
    channel_name: str,
    sender_name: str,
    attachments: list[dict[str, str]],
    categories: list[dict[str, Any]],
    ref_date: date | None = None,
) -> dict[str, Any]:
    ref = ref_date or date.today()
    clean = " ".join(text.split())
    deadline_iso, deadline_label = _extract_explicit_deadline(clean, ref)
    cat_kind, cat_name = _suggest_category(clean, channel_name, categories)

    lower = clean.lower()
    is_announcement = any(
        w in lower for w in ("announcement", "notice", "attention", "everyone", "all students", "review", "meeting", "schedule")
    )

    # Break compound action items cleanly into simple bullet points
    clauses = [
        c.strip(" .")
        for c in re.split(r"(?<=[.!?])\s+|,\s+and\s+|,\s+(?=[A-Za-z])|\s+and\s+(?=[a-z]+)|\s*;\s*", clean)
        if len(c.strip(" .")) > 6
    ]
    bullets: list[str] = []
    for cl in clauses[:6]:
        trimmed = re.sub(r"^(?:we|you|team)\s+(?:need\s+to|must|should)\s+", "", cl, flags=re.I)
        sentence = trimmed[0].upper() + trimmed[1:] if trimmed else cl
        if not sentence.endswith("."):
            sentence += "."
        bullets.append(sentence)
    if not bullets:
        bullets = [clean]

    decisions: list[str] = []
    for cl in clauses:
        if any(w in cl.lower() for w in ("decided", "approved", "confirmed", "agreed", "finalized", "scheduled")):
            decisions.append(cl[0].upper() + cl[1:])

    instructions: list[str] = []
    for cl in clauses:
        if any(w in cl.lower() for w in ("must", "please", "submit", "need to", "bring", "ensure", "prepare")):
            instructions.append(cl[0].upper() + cl[1:])

    assignee_match = re.search(r"(?:assigned to|owner:|responsible:)\s*@?([A-Za-z0-9_ .-]{2,30})", clean, re.I)
    if not assignee_match:
        mention = re.search(r"@([A-Za-z0-9_.-]{2,24})", clean)
        assigned_person = mention.group(1) if mention else "Not specified"
    else:
        assigned_person = assignee_match.group(1).strip()

    priority = "High" if any(w in lower for w in ("urgent", "asap", "critical", "final", "exam", "review", "before")) else "Medium"

    action_verbs = ("finalize", "complete", "submit", "prepare", "build", "fix", "review", "upload", "implement", "test", "need to", "update", "create")
    assigned_tasks: list[dict[str, Any]] = []
    if any(v in lower for v in action_verbs):
        title = f"{channel_name} — Action Items"
        if "project" in lower and "submission" in lower or "review" in lower:
            title = "Project Submission – Important Tasks"
        elif len(bullets) == 1:
            title = bullets[0].rstrip(".")[:80]
        assigned_tasks.append(
            {
                "title": title,
                "bullets": bullets[:5],
                "assigned_person": assigned_person,
                "deadline": deadline_iso,
                "deadline_label": deadline_label,
                "priority": priority,
            }
        )

    deadlines = [deadline_label] if deadline_label != "Not specified" else ["Not specified"]
    short_summary = bullets[0] if bullets else clean[:160]
    title = (
        "Project Submission – Important Tasks"
        if ("ui prototype" in lower and "backend api" in lower)
        else f"{cat_name}: {short_summary[:70].rstrip('.')}"
    )

    return {
        "title": title,
        "short_summary": short_summary,
        "bullets": bullets,
        "decisions": decisions or ["Not specified"],
        "instructions": instructions or ["Not specified"],
        "assigned_tasks": assigned_tasks,
        "deadlines": deadlines,
        "suggested_category_kind": cat_kind,
        "suggested_category_name": cat_name,
        "is_announcement": is_announcement,
        "engine_used": "Local Extraction",
    }


def analyze_conversation(
    text: str,
    channel_name: str,
    sender_name: str,
    attachments: list[dict[str, str]],
    categories: list[dict[str, Any]],
    config: AppConfig,
) -> dict[str, Any]:
    """Use OpenAI API if configured; fall back safely to grounded local extraction."""
    if not config.openai_configured:
        return analyze_local_grounded(text, channel_name, sender_name, attachments, categories)

    cat_names = ", ".join(f"{c['kind']}:{c['name']}" for c in categories)
    system_prompt = (
        "You are SlackSync, a strictly grounded personal productivity assistant. "
        "Convert the Slack message into simple, everyday English using bullet points. "
        "NEVER invent deadlines, assignees, or decisions. If unclear, use 'Not specified'. "
        "Return strict JSON with keys: title, short_summary, bullets (array of short strings), "
        "decisions (array), instructions (array), assigned_tasks (array of {title, bullets, assigned_person, deadline (YYYY-MM-DD or ''), deadline_label, priority (High|Medium|Low)}), "
        "deadlines (array of strings), suggested_category_kind (subject|club|project), "
        "suggested_category_name, is_announcement (boolean)."
    )
    user_prompt = (
        f"Today's date: {date.today().isoformat()}\n"
        f"Channel: {channel_name}\nSender: {sender_name}\n"
        f"Available categories: {cat_names}\n"
        f"Attachments: {json.dumps(attachments)}\n"
        f"Message:\n{text}"
    )

    body = json.dumps(
        {
            "model": config.openai_model,
            "response_format": {"type": "json_object"},
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        f"{config.openai_base_url}/chat/completions",
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {config.openai_api_key}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        content = payload["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        parsed["engine_used"] = f"OpenAI ({config.openai_model})"
        return parsed
    except Exception:
        return analyze_local_grounded(text, channel_name, sender_name, attachments, categories)


def build_digest(summaries: list[dict[str, Any]], tasks: list[dict[str, Any]], reminders: list[dict[str, Any]]) -> dict[str, Any]:
    today = date.today().isoformat()
    week_end = (date.today() + timedelta(days=7)).isoformat()

    pending_tasks = [t for t in tasks if t["status"] in ("Pending", "In Progress", "Overdue")]
    overdue_tasks = [t for t in tasks if t["status"] == "Overdue"]
    upcoming_tasks = [
        t for t in pending_tasks
        if t.get("deadline") and today <= t["deadline"] <= week_end
    ]
    announcements = [s for s in summaries if s.get("is_announcement")]
    today_summaries = [s for s in summaries if (s.get("message_date") or s.get("created_at", "")[:10]) == today]
    week_summaries = [
        s for s in summaries
        if (s.get("message_date") or s.get("created_at", "")[:10]) >= (date.today() - timedelta(days=7)).isoformat()
    ]

    return {
        "daily_summary": {
            "date": today,
            "conversation_count": len(today_summaries) if today_summaries else len(summaries[:3]),
            "highlights": [s["short_summary"] for s in (today_summaries or summaries[:3])],
        },
        "weekly_summary": {
            "range": f"{(date.today() - timedelta(days=7)).isoformat()} to {today}",
            "conversation_count": len(week_summaries),
            "highlights": [s["short_summary"] for s in week_summaries[:6]],
        },
        "important_announcements": announcements[:8],
        "pending_responsibilities": pending_tasks[:10],
        "upcoming_deadlines": upcoming_tasks[:10],
        "overdue_tasks": overdue_tasks,
        "active_reminders": [r for r in reminders if r["status"] == "Pending"][:10],
    }
