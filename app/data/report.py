"""Read-only queries for the creator's Progress view (R16, N5).

Nothing here changes data. Only the creator route calls it.
"""

from contextlib import closing

from .db import get_connection


def students():
    """Every student with their roadmap, if any, oldest account first."""
    with closing(get_connection()) as connection:
        return connection.execute(
            "SELECT u.id, u.email, u.is_demo, u.created_at,"
            " r.id AS roadmap_id, r.source, r.role_title, r.job_posting,"
            " r.started_at, r.reviewed_at"
            " FROM users u LEFT JOIN roadmaps r ON r.user_id = u.id"
            " WHERE u.role = 'student'"
            " ORDER BY u.is_demo, u.created_at"
        ).fetchall()


def active_links():
    """Every active link, with its student and day number."""
    with closing(get_connection()) as connection:
        return connection.execute(
            "SELECT r.user_id, d.day_number, s.url, s.submitted_at"
            " FROM submissions s"
            " JOIN roadmap_days d ON d.id = s.roadmap_day_id"
            " JOIN roadmaps r ON r.id = d.roadmap_id"
            " WHERE s.replaced_at IS NULL"
            " ORDER BY r.user_id, d.day_number"
        ).fetchall()
