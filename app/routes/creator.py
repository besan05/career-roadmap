"""Screen 6: Progress view, creator only, read-only (R16, N1, N5)."""

import logging

from flask import Blueprint, render_template

from ..rules import report
from .guard import creator_only

bp = Blueprint("creator", __name__)
log = logging.getLogger(__name__)


@bp.get("/progress")
@creator_only
def progress():
    try:
        numbers, rows = report.progress_table()
    except Exception:
        # design.md: a red box, never a stack trace (rules.md 8).
        log.exception("Could not build the progress table")
        return render_template("progress.html", failed=True), 500
    return render_template("progress.html", failed=False, numbers=numbers,
                           rows=rows)
