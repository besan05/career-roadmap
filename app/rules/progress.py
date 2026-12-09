"""Where a student is in their plan (data-model.md, "Derived values").

Nothing here is stored: completed, current and locked days are worked
out from the active submissions every time (R10–R13).
"""

from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from ..data import roadmaps

# rules.md 9: times are stored in UTC and shown in Jordan time. Jordan
# has kept UTC+3 all year since 2022, so a fixed offset is enough and
# needs no time-zone database on Windows.
JORDAN = timezone(timedelta(hours=3))

MAX_LINK_LENGTH = 2000


def jordan_time(utc_text):
    if not utc_text:
        return ""
    moment = datetime.fromisoformat(utc_text).astimezone(JORDAN)
    return moment.strftime("%Y-%m-%d %H:%M")


def jordan_date(utc_text):
    return datetime.fromisoformat(utc_text).astimezone(JORDAN).date()


def student_state(user_id):
    """Everything the Roadmap and Completion screens show, or None if
    the student has no plan yet."""
    roadmap = roadmaps.get_roadmap(user_id)
    if roadmap is None:
        return None

    days = []
    current_day = None
    for row in roadmaps.get_days(user_id):
        if row["submitted_at"]:
            status = "completed"
        elif current_day is None:
            # Current day: the lowest day without an active link (R11).
            status = "current"
            current_day = row["day_number"]
        else:
            # R12: every day after the current one is locked.
            status = "locked"
        days.append({
            "number": row["day_number"],
            "title": row["title"],
            "instructions": row["instructions"],
            "expected_evidence": row["expected_evidence"],
            "url": row["url"],
            "submitted_at": jordan_time(row["submitted_at"]),
            "submitted_at_utc": row["submitted_at"],
            "status": status,
        })

    completed = sum(1 for day in days if day["status"] == "completed")
    return {
        "roadmap": roadmap,
        "days": days,
        "completed": completed,
        "current_day": current_day,
        "finished": completed == len(days) == 10,
        # R9: a different plan can be chosen only before day 1 is sent.
        "can_choose_again": completed == 0,
    }


def completion_numbers(state):
    """Started, Finished and Days taken for screen 5."""
    started_utc = state["roadmap"]["started_at"]
    finished_utc = state["days"][-1]["submitted_at_utc"]
    taken = (jordan_date(finished_utc) - jordan_date(started_utc)).days + 1
    return {
        "started": jordan_time(started_utc),
        "finished": jordan_time(finished_utc),
        "days_taken": taken,
    }


def is_valid_link(url):
    """R10: only a full http or https link with an address is accepted."""
    if not url or len(url) > MAX_LINK_LENGTH:
        return False
    if any(character.isspace() for character in url):
        return False
    parts = urlsplit(url)
    return parts.scheme in ("http", "https") and "." in parts.netloc
