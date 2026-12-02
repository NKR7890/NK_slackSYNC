"""Slack synchronization pipeline: read-only fetch -> AI analyze -> organize user workspace."""
from __future__ import annotations

from typing import Any

from .ai_engine import analyze_conversation
from .config import AppConfig
from .db import UserScopedRepo
from .slack_client import SlackAuthError, fetch_workspace_snapshot


def run_slack_sync(repo: UserScopedRepo, config: AppConfig) -> dict[str, Any]:
    token = repo.get_decrypted_slack_token()
    if not token:
        raise RuntimeError("No Slack account is currently connected.")

    try:
        snapshot = fetch_workspace_snapshot(token)
    except SlackAuthError as exc:
        status = "revoked" if "revoked" in exc.code else "expired"
        repo.update_slack_status(status, last_error=str(exc), synced=False)
        repo.push_notification(
            "Slack Connection Needs Attention",
            str(exc),
            kind="warning",
            link_section="settings",
        )
        raise

    categories = repo.list_categories()
    added_summaries = 0
    added_tasks = 0
    added_docs = 0

    for msg in snapshot["messages"]:
        conv_id = repo.upsert_conversation(
            channel_id=msg["channel_id"],
            channel_name=msg["channel_name"],
            message_ts=msg["message_ts"],
            thread_ts=msg.get("thread_ts", ""),
            sender_name=msg["sender_name"],
            raw_text=msg["raw_text"],
            slack_permalink=msg["slack_permalink"],
            message_date=msg["message_date"],
            is_demo=False,
        )

        # Avoid duplicating summaries if already processed
        existing_sums = [s for s in repo.list_summaries() if s.get("conversation_id") == conv_id]
        if existing_sums:
            continue

        analysis = analyze_conversation(
            text=msg["raw_text"],
            channel_name=msg["channel_name"],
            sender_name=msg["sender_name"],
            attachments=msg.get("attachments", []),
            categories=categories,
            config=config,
        )
        analysis["slack_permalink"] = msg["slack_permalink"]

        sum_id = repo.save_ai_summary(analysis, conv_id, is_demo=False)
        added_summaries += 1

        cat_kind = analysis.get("suggested_category_kind", "subject")
        cat_name = analysis.get("suggested_category_name", "General")

        created_task_id = ""
        created_task_title = ""
        doc_names = [a["name"] for a in msg.get("attachments", [])]

        for t_info in analysis.get("assigned_tasks", []):
            task_obj = repo.create_task(
                {
                    "title": t_info.get("title") or analysis["title"],
                    "bullets": t_info.get("bullets") or analysis.get("bullets", []),
                    "category_kind": cat_kind,
                    "category_name": cat_name,
                    "assigned_person": t_info.get("assigned_person") or "Not specified",
                    "creation_date": msg["message_date"],
                    "deadline": t_info.get("deadline") or "",
                    "deadline_label": t_info.get("deadline_label") or "Not specified",
                    "priority": t_info.get("priority") or "Medium",
                    "status": "Pending",
                    "slack_permalink": msg["slack_permalink"],
                    "related_docs": doc_names,
                    "source_summary_id": sum_id,
                    "is_demo": False,
                }
            )
            created_task_id = task_obj["id"]
            created_task_title = task_obj["title"]
            added_tasks += 1

        if analysis.get("is_announcement"):
            deadlines = analysis.get("deadlines") or []
            ev_date = msg["message_date"]
            for t_info in analysis.get("assigned_tasks", []):
                if t_info.get("deadline") and len(t_info["deadline"]) == 10:
                    ev_date = t_info["deadline"]
                    break
            repo.create_calendar_event(
                {
                    "title": analysis["title"],
                    "event_type": "announcement",
                    "event_date": ev_date,
                    "event_time": "Announcement",
                    "description": analysis["short_summary"],
                    "category_kind": cat_kind,
                    "category_name": cat_name,
                    "task_id": created_task_id,
                    "slack_permalink": msg["slack_permalink"],
                    "related_docs": doc_names,
                    "is_demo": False,
                }
            )

        for att in msg.get("attachments", []):
            repo.create_document(
                {
                    "name": att["name"],
                    "file_type": att["file_type"],
                    "category_kind": cat_kind,
                    "category_name": cat_name,
                    "task_id": created_task_id,
                    "task_title": created_task_title,
                    "conversation_id": conv_id,
                    "conversation_label": msg["channel_name"],
                    "slack_permalink": msg["slack_permalink"],
                    "url": att["url"],
                    "upload_date": msg["message_date"],
                    "is_demo": False,
                }
            )
            added_docs += 1

    repo.update_slack_status("connected", last_error="", synced=True)
    repo.push_notification(
        "Slack Synchronized",
        f"Processed {added_summaries} new conversations, {added_tasks} tasks, and {added_docs} resources.",
        kind="success",
        link_section="overview",
    )
    return {
        "team_name": snapshot["team_name"],
        "processed_messages": len(snapshot["messages"]),
        "new_summaries": added_summaries,
        "new_tasks": added_tasks,
        "new_documents": added_docs,
    }
