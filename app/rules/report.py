"""The numbers and rows of the creator's Progress view (R16, D51).

The Demo Student is shown, labelled, and left out of every number.
"""

from datetime import datetime, timezone

from ..data import report
from .progress import jordan_time


def progress_table():
    links_by_student = {}
    for link in report.active_links():
        links_by_student.setdefault(link["user_id"], []).append({
            "day": link["day_number"],
            "url": link["url"],
            "time": jordan_time(link["submitted_at"]),
            "submitted_at": link["submitted_at"],
        })

    now = datetime.now(timezone.utc)
    rows = []
    for student in report.students():
        links = links_by_student.get(student["id"], [])
        done = len(links)
        if student["roadmap_id"] is None:
            plan, current = "No plan yet", "Not started"
        else:
            plan = ("From posting · " + student["role_title"]
                    if student["source"] == "posting"
                    else student["role_title"])
            current = "Finished" if done == 10 else f"Day {done + 1} of 10"
        days_in = ""
        if student["started_at"]:
            started = datetime.fromisoformat(student["started_at"])
            days_in = (now - started).days + 1
        rows.append({
            "email": student["email"],
            "is_demo": bool(student["is_demo"]),
            "plan": plan,
            "posting": student["job_posting"],
            "started": jordan_time(student["started_at"]) or "—",
            "current": current,
            "done": done,
            "last": links[-1]["time"] if links else "—",
            "days_in": days_in or "—",
            "reviewed": bool(student["reviewed_at"]),
            "links": links,
        })

    counted = [row for row in rows if not row["is_demo"]]
    numbers = {
        "signed_up": len(counted),
        "started": sum(1 for row in counted if row["plan"] != "No plan yet"),
        "finished": sum(1 for row in counted if row["done"] == 10),
        "reviewed": sum(1 for row in counted if row["reviewed"]),
    }
    return numbers, rows
