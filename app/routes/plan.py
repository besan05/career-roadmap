"""Screen 3: Choose your target (R4–R9, R5b, R7)."""

from flask import (Blueprint, abort, g, redirect, render_template, request,
                   url_for)

from ..ai import planner
from ..data import roadmaps, users
from ..rules import plans, progress
from .guard import students_only

bp = Blueprint("plan", __name__)

MAX_POSTING_LENGTH = 6000
MAX_ATTEMPTS = 3

# Messages from design.md, screen 3.
EMPTY = "Paste the job posting first."
TOO_LONG = "This posting is too long. Paste only the job description part."
NOT_IT = ("This doesn't look like an IT job posting. Paste a different one "
          "or pick a role below.")
AI_FAILED_FREE = ("We couldn't build a plan from this posting right now. "
                  "Your tries were not used. Pick a role below to start "
                  "today, or try again in a few minutes.")
AI_FAILED = ("We couldn't build a plan from this posting right now. Pick a "
             "role below to start today, or try again in a few minutes.")


@bp.get("/choose")
@students_only
def choose():
    # A student has at most one plan: with one, the Roadmap opens instead.
    if progress.student_state(g.current_user["id"]) is not None:
        return redirect(url_for("auth.home"))
    return _render()


@bp.post("/choose/template")
@students_only
def use_template():
    template_id = request.form.get("template_id", "")
    if plans.load_template(template_id) is None:
        abort(404)
    plans.start_from_template(g.current_user["id"], template_id)
    return redirect(url_for("auth.home"))


@bp.post("/choose/posting")
@students_only
def use_posting():
    user = g.current_user
    if progress.student_state(user["id"]) is not None:
        return redirect(url_for("auth.home"))
    posting = request.form.get("posting", "").strip()

    # R5: checked here before anything is sent to the AI.
    if _tries_left(user) == 0:
        return _render(), 400
    if not posting:
        return _render(posting, error=EMPTY), 400
    if len(posting) > MAX_POSTING_LENGTH:
        return _render(posting, error=TOO_LONG), 400

    outcome = planner.plan_from_posting(posting)
    if outcome.answered:
        # D57: counted once, and only because an AI answered.
        users.count_posting_attempt(user["id"])

    if outcome.result == planner.PLAN:
        roadmaps.create_roadmap(user["id"], source="posting",
                                plan=outcome.plan, job_posting=posting)
        return redirect(url_for("auth.home"))
    if outcome.result == planner.REFUSED:
        return _render(posting, error=NOT_IT), 422
    # R7: the templates are the fallback; the student never sees an error page.
    message = AI_FAILED if outcome.answered else AI_FAILED_FREE
    return _render(posting, error=message, ai_failed=True), 503


def _tries_left(user):
    fresh = users.get_user_by_id(user["id"])
    return max(0, MAX_ATTEMPTS - fresh["posting_attempts"])


def _render(posting="", error=None, ai_failed=False):
    return render_template(
        "choose.html", templates=plans.list_templates(), posting=posting,
        error=error, ai_failed=ai_failed,
        tries_left=_tries_left(g.current_user),
        max_length=MAX_POSTING_LENGTH,
        mascot_line=progress.mascot_line(None),
    )
