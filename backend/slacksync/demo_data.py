"""Explicit, clearly labeled Sample Demo Data loader (never injected automatically)."""
from __future__ import annotations

from datetime import date, timedelta

from .db import UserScopedRepo


def load_demo_workspace(repo: UserScopedRepo) -> dict[str, int]:
    """Populate clearly badged is_demo=True items for exploration without live Slack credentials."""
    repo.clear_demo_data()
    today = date.today()
    friday = today + timedelta(days=(4 - today.weekday()) % 7 or 7)
    tomorrow = today + timedelta(days=1)
    next_week = today + timedelta(days=5)
    yesterday = today - timedelta(days=1)

    # 1. Exact prompt example: Project Submission
    c1 = repo.upsert_conversation(
        channel_id="C_DEMO_CAPSTONE",
        channel_name="#cs-capstone",
        message_ts="1733100001.000100",
        sender_name="Prof. Mehta",
        raw_text="We need to finalize the UI prototype, complete the backend API integration, and submit the project documentation before Friday's review.",
        slack_permalink="https://app.slack.com/client/DEMO/C_DEMO_CAPSTONE",
        message_date=today.isoformat(),
        is_demo=True,
    )
    s1 = repo.save_ai_summary(
        {
            "title": "Project Submission – Important Tasks",
            "short_summary": "Finalize UI prototype, complete backend API integration, and submit documentation before Friday's review.",
            "bullets": [
                "Finalize the UI prototype.",
                "Complete backend API integration.",
                "Prepare project documentation.",
                f"Deadline: {friday.strftime('%A')} ({friday.isoformat()}).",
                f"Review meeting: {friday.strftime('%A')} ({friday.isoformat()}).",
            ],
            "decisions": ["Review scheduled for Friday."],
            "instructions": ["Submit project documentation before the Friday review session."],
            "assigned_tasks": [{"title": "Project Submission – Important Tasks"}],
            "deadlines": [friday.isoformat()],
            "suggested_category_kind": "subject",
            "suggested_category_name": "Computer Science",
            "is_announcement": True,
            "engine_used": "Demo Sample (Grounded Format)",
            "slack_permalink": "https://app.slack.com/client/DEMO/C_DEMO_CAPSTONE",
        },
        c1,
        is_demo=True,
    )
    t1 = repo.create_task(
        {
            "title": "Project Submission – Important Tasks",
            "bullets": [
                "Finalize the UI prototype.",
                "Complete backend API integration.",
                "Prepare and submit project documentation.",
            ],
            "category_kind": "subject",
            "category_name": "Computer Science",
            "assigned_person": "Not specified",
            "creation_date": today.isoformat(),
            "deadline": friday.isoformat(),
            "deadline_label": f"Friday ({friday.isoformat()})",
            "priority": "High",
            "status": "In Progress",
            "slack_permalink": "https://app.slack.com/client/DEMO/C_DEMO_CAPSTONE",
            "related_docs": ["UI Prototype (Figma)", "Backend Documentation (PDF)"],
            "source_summary_id": s1,
            "is_demo": True,
            "skip_auto_events": True,
        }
    )
    repo.create_document(
        {
            "name": "UI Prototype — Capstone Figma Workspace",
            "file_type": "Website Link",
            "category_kind": "subject",
            "category_name": "Computer Science",
            "task_id": t1["id"],
            "task_title": t1["title"],
            "conversation_id": c1,
            "conversation_label": "#cs-capstone",
            "slack_permalink": "https://app.slack.com/client/DEMO/C_DEMO_CAPSTONE",
            "url": "https://www.figma.com",
            "upload_date": today.isoformat(),
            "is_demo": True,
        }
    )
    repo.create_document(
        {
            "name": "Backend_API_Documentation_v2.pdf",
            "file_type": "PDF",
            "category_kind": "subject",
            "category_name": "Computer Science",
            "task_id": t1["id"],
            "task_title": t1["title"],
            "conversation_id": c1,
            "conversation_label": "#cs-capstone",
            "slack_permalink": "https://app.slack.com/client/DEMO/C_DEMO_CAPSTONE",
            "url": "https://docs.python.org/3/",
            "upload_date": today.isoformat(),
            "is_demo": True,
        }
    )
    repo.create_calendar_event(
        {
            "title": "Project Submission & Review Meeting",
            "event_type": "meeting",
            "event_date": friday.isoformat(),
            "event_time": "14:00",
            "description": "Finalize UI prototype, backend API integration, and project documentation.",
            "category_kind": "subject",
            "category_name": "Computer Science",
            "task_id": t1["id"],
            "slack_permalink": "https://app.slack.com/client/DEMO/C_DEMO_CAPSTONE",
            "related_docs": ["UI Prototype — Capstone Figma Workspace", "Backend_API_Documentation_v2.pdf"],
            "is_demo": True,
        }
    )
    repo.create_reminder(
        {
            "task_id": t1["id"],
            "title": f"1 day before: Project Submission & Review ({friday.isoformat()})",
            "remind_at": (friday - timedelta(days=1)).isoformat(),
            "offset_label": "1 day before",
            "is_demo": True,
        }
    )

    # 2. Robotics Club event & document
    c2 = repo.upsert_conversation(
        channel_id="C_DEMO_ROBOTICS",
        channel_name="#robotics-hardware",
        message_ts="1733100002.000200",
        sender_name="Aarav (Club Lead)",
        raw_text="Announcement: Autonomous rover PID tuning session is scheduled for tomorrow at 4:30 PM in Lab 3. Please review the sensor wiring Excel sheet beforehand.",
        slack_permalink="https://app.slack.com/client/DEMO/C_DEMO_ROBOTICS",
        message_date=today.isoformat(),
        is_demo=True,
    )
    s2 = repo.save_ai_summary(
        {
            "title": "Robotics Club – PID Tuning Lab Session",
            "short_summary": "PID tuning session tomorrow at 4:30 PM in Lab 3; review sensor wiring sheet beforehand.",
            "bullets": [
                "Attend autonomous rover PID tuning session in Lab 3.",
                "Review the sensor wiring Excel sheet before arriving.",
                f"Schedule: Tomorrow ({tomorrow.isoformat()}) at 4:30 PM.",
            ],
            "decisions": ["Session confirmed for Lab 3 at 4:30 PM."],
            "instructions": ["Review the sensor wiring spreadsheet before the lab."],
            "assigned_tasks": [{"title": "Review sensor wiring Excel sheet"}],
            "deadlines": [tomorrow.isoformat()],
            "suggested_category_kind": "club",
            "suggested_category_name": "Robotics Club",
            "is_announcement": True,
            "engine_used": "Demo Sample (Grounded Format)",
            "slack_permalink": "https://app.slack.com/client/DEMO/C_DEMO_ROBOTICS",
        },
        c2,
        is_demo=True,
    )
    t2 = repo.create_task(
        {
            "title": "Review rover sensor wiring sheet for PID lab",
            "bullets": [
                "Check pin mappings on the Excel sheet.",
                "Bring laptop to Lab 3 at 4:30 PM.",
            ],
            "category_kind": "club",
            "category_name": "Robotics Club",
            "assigned_person": "Club Members",
            "creation_date": today.isoformat(),
            "deadline": tomorrow.isoformat(),
            "deadline_label": f"Tomorrow ({tomorrow.isoformat()})",
            "priority": "Medium",
            "status": "Pending",
            "slack_permalink": "https://app.slack.com/client/DEMO/C_DEMO_ROBOTICS",
            "related_docs": ["Rover_Sensor_Pinout.xlsx"],
            "source_summary_id": s2,
            "is_demo": True,
            "skip_auto_events": True,
        }
    )
    repo.create_document(
        {
            "name": "Rover_Sensor_Pinout.xlsx",
            "file_type": "Excel File",
            "category_kind": "club",
            "category_name": "Robotics Club",
            "task_id": t2["id"],
            "task_title": t2["title"],
            "conversation_id": c2,
            "conversation_label": "#robotics-hardware",
            "slack_permalink": "https://app.slack.com/client/DEMO/C_DEMO_ROBOTICS",
            "url": "https://docs.google.com/spreadsheets/",
            "upload_date": today.isoformat(),
            "is_demo": True,
        }
    )
    repo.create_calendar_event(
        {
            "title": "Robotics Club: Rover PID Tuning Session",
            "event_type": "club_event",
            "event_date": tomorrow.isoformat(),
            "event_time": "16:30",
            "description": "Lab 3 autonomous rover tuning session.",
            "category_kind": "club",
            "category_name": "Robotics Club",
            "task_id": t2["id"],
            "slack_permalink": "https://app.slack.com/client/DEMO/C_DEMO_ROBOTICS",
            "related_docs": ["Rover_Sensor_Pinout.xlsx"],
            "is_demo": True,
        }
    )

    # 3. Mathematics overdue / completed examples + Coding Club
    t3 = repo.create_task(
        {
            "title": "Discrete Math — Set Theory Worksheet",
            "bullets": ["Solve problems 1-10 on relations and equivalence classes."],
            "category_kind": "subject",
            "category_name": "Mathematics",
            "assigned_person": "You",
            "creation_date": (today - timedelta(days=4)).isoformat(),
            "deadline": yesterday.isoformat(),
            "deadline_label": yesterday.isoformat(),
            "priority": "High",
            "status": "Overdue",
            "slack_permalink": "https://app.slack.com/client/DEMO/C_DEMO_MATH",
            "related_docs": ["Set_Theory_Google_Doc"],
            "is_demo": True,
            "skip_auto_events": True,
        }
    )
    repo.create_document(
        {
            "name": "Set_Theory_Notes_and_Problems",
            "file_type": "Google Docs",
            "category_kind": "subject",
            "category_name": "Mathematics",
            "task_id": t3["id"],
            "task_title": t3["title"],
            "conversation_id": c1,
            "conversation_label": "#discrete-math",
            "slack_permalink": "https://app.slack.com/client/DEMO/C_DEMO_MATH",
            "url": "https://docs.google.com/document/",
            "upload_date": (today - timedelta(days=2)).isoformat(),
            "is_demo": True,
        }
    )
    repo.create_task(
        {
            "title": "Data Structures — Binary Search Tree Lab",
            "bullets": ["Implemented AVL rotations and passed unit tests."],
            "category_kind": "subject",
            "category_name": "Data Structures",
            "assigned_person": "You",
            "creation_date": (today - timedelta(days=5)).isoformat(),
            "deadline": next_week.isoformat(),
            "deadline_label": next_week.isoformat(),
            "priority": "Low",
            "status": "Completed",
            "slack_permalink": "https://app.slack.com/client/DEMO/C_DEMO_DSA",
            "related_docs": [],
            "is_demo": True,
            "skip_auto_events": True,
        }
    )
    repo.create_calendar_event(
        {
            "title": "DSA Assignment Window Closes",
            "event_type": "assignment",
            "event_date": next_week.isoformat(),
            "event_time": "23:59",
            "description": "Data Structures Binary Search Tree Lab submission.",
            "category_kind": "subject",
            "category_name": "Data Structures",
            "task_id": "",
            "slack_permalink": "https://app.slack.com/client/DEMO/C_DEMO_DSA",
            "related_docs": [],
            "is_demo": True,
        }
    )
    repo.create_reminder(
        {
            "task_id": t3["id"],
            "title": "Overdue: Submit Discrete Math Set Theory Worksheet",
            "remind_at": today.isoformat(),
            "offset_label": "Overdue alert",
            "is_demo": True,
        }
    )

    repo.push_notification(
        "Sample Demo Data Loaded",
        "You are viewing clearly labeled DEMO DATA. Connect your real Slack account anytime in Settings.",
        kind="demo",
        link_section="overview",
    )
    return {"summaries": 2, "tasks": 4, "documents": 4, "events": 3}
