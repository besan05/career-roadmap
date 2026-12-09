"""Reading and writing roadmaps, their days and submissions
(data-model.md). Every query takes the logged-in user's id, never an id
from the URL or a form (rules.md 6, N1)."""

import sqlite3
from contextlib import closing

from .db import get_connection, utc_now


def create_roadmap(user_id, source, plan, template_id=None, job_posting=None):
    """Save a checked plan as the student's roadmap with its 10 days.

    Returns False and saves nothing if the student already has one.
    """
    with closing(get_connection()) as connection:
        try:
            with connection:
                cursor = connection.execute(
                    "INSERT INTO roadmaps (user_id, source, template_id,"
                    " role_title, project_goal, job_posting, started_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (user_id, source, template_id, plan["role_title"].strip(),
                     plan["project_goal"].strip(), job_posting, utc_now()),
                )
                connection.executemany(
                    "INSERT INTO roadmap_days (roadmap_id, day_number, title,"
                    " instructions, expected_evidence)"
                    " VALUES (?, ?, ?, ?, ?)",
                    [
                        (cursor.lastrowid, day["day"], day["title"].strip(),
                         day["instructions"].strip(),
                         day["expected_evidence"].strip())
                        for day in plan["days"]
                    ],
                )
        except sqlite3.IntegrityError:
            # roadmaps.user_id is UNIQUE: a second plan is refused.
            return False
    return True


def get_roadmap(user_id):
    with closing(get_connection()) as connection:
        return connection.execute(
            "SELECT * FROM roadmaps WHERE user_id = ?", (user_id,)
        ).fetchone()


def get_days(user_id):
    """The student's 10 days, each with its active submission if any."""
    with closing(get_connection()) as connection:
        return connection.execute(
            "SELECT d.id, d.day_number, d.title, d.instructions,"
            " d.expected_evidence, s.url, s.submitted_at"
            " FROM roadmap_days d"
            " JOIN roadmaps r ON r.id = d.roadmap_id"
            " LEFT JOIN submissions s"
            "   ON s.roadmap_day_id = d.id AND s.replaced_at IS NULL"
            " WHERE r.user_id = ?"
            " ORDER BY d.day_number",
            (user_id,),
        ).fetchall()


class DayNotCurrent(Exception):
    """The day is locked or already has an active link (N3)."""


def save_submission(user_id, day_number, url):
    """Save the link for the student's current day.

    N3: evidence is accepted only for the current day. The check and
    the insert happen in one transaction, so two tabs cannot both save.
    """
    with closing(get_connection()) as connection:
        with connection:
            # BEGIN IMMEDIATE takes the write lock before the check.
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT d.id, d.day_number FROM roadmap_days d"
                " JOIN roadmaps r ON r.id = d.roadmap_id"
                " WHERE r.user_id = ? AND NOT EXISTS ("
                "   SELECT 1 FROM submissions s"
                "   WHERE s.roadmap_day_id = d.id AND s.replaced_at IS NULL)"
                " ORDER BY d.day_number LIMIT 1",
                (user_id,),
            ).fetchone()
            if current is None or current["day_number"] != day_number:
                raise DayNotCurrent()
            # N4: the time comes from the server, never from the student.
            connection.execute(
                "INSERT INTO submissions (roadmap_day_id, url, submitted_at)"
                " VALUES (?, ?, ?)",
                (current["id"], url, utc_now()),
            )


def delete_unstarted_roadmap(user_id):
    """Delete the student's roadmap and its days, only if no link was
    ever submitted (R9). Returns True if something was deleted."""
    with closing(get_connection()) as connection:
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            roadmap = connection.execute(
                "SELECT id FROM roadmaps WHERE user_id = ?", (user_id,)
            ).fetchone()
            if roadmap is None:
                return False
            has_links = connection.execute(
                "SELECT 1 FROM submissions s"
                " JOIN roadmap_days d ON d.id = s.roadmap_day_id"
                " WHERE d.roadmap_id = ? LIMIT 1",
                (roadmap["id"],),
            ).fetchone()
            if has_links:
                # N3: a plan with any link is never deleted.
                return False
            # No cascade in schema.sql: each delete is written out.
            connection.execute(
                "DELETE FROM roadmap_days WHERE roadmap_id = ?",
                (roadmap["id"],),
            )
            connection.execute(
                "DELETE FROM roadmaps WHERE id = ?", (roadmap["id"],)
            )
    return True
