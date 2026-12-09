"""Screens 4 and 5: the Roadmap and Completion (R9–R15, N2–N4)."""

from flask import (Blueprint, abort, g, redirect, render_template, request,
                   session, url_for)

from ..data import roadmaps
from ..rules import progress
from .guard import students_only

bp = Blueprint("roadmap", __name__)

INVALID_LINK = "Please enter a valid link (e.g. https://...)."
ALREADY_SUBMITTED = "This day was already submitted."
SAVE_FAILED = ("We couldn't save your link. Nothing was saved. Check your "
               "connection and press Submit again.")


def _state_or_choose():
    state = progress.student_state(g.current_user["id"])
    if state is None:
        return None, redirect(url_for("plan.choose"))
    return state, None


@bp.get("/roadmap")
@students_only
def show():
    state, elsewhere = _state_or_choose()
    if elsewhere:
        return elsewhere
    return _render(state, open_day=state["current_day"])


@bp.get("/roadmap/day/<int:day_number>")
@students_only
def day(day_number):
    state, elsewhere = _state_or_choose()
    if elsewhere:
        return elsewhere
    if not 1 <= day_number <= len(state["days"]):
        abort(404)
    # R12: a locked day cannot be opened, even by typing its address.
    if state["days"][day_number - 1]["status"] == "locked":
        abort(403)
    return _render(state, open_day=day_number)


@bp.post("/roadmap/submit")
@students_only
def submit():
    state, elsewhere = _state_or_choose()
    if elsewhere:
        return elsewhere
    url = request.form.get("url", "").strip()
    day_number = request.form.get("day_number", type=int)

    if day_number != state["current_day"]:
        # N3: a locked or completed day never takes a link.
        return _render(state, open_day=state["current_day"],
                       notice=ALREADY_SUBMITTED), 409
    # R10: checked in the browser and again here.
    if not progress.is_valid_link(url):
        return _render(state, open_day=day_number, error=INVALID_LINK,
                       typed_url=url), 400
    try:
        roadmaps.save_submission(g.current_user["id"], day_number, url)
    except roadmaps.LinkAlreadyUsed as used:
        message = (f"You already submitted this link on day "
                   f"{used.day_number}. Share the work you did today.")
        return _render(state, open_day=day_number, error=message,
                       typed_url=url), 400
    except roadmaps.DayNotCurrent:
        state = progress.student_state(g.current_user["id"])
        return _render(state, open_day=state["current_day"],
                       notice=ALREADY_SUBMITTED), 409
    except Exception:
        return _render(state, open_day=day_number, error=SAVE_FAILED,
                       typed_url=url), 500
    # Shown once on the next page, so the mascot can celebrate the day.
    session["just_finished_day"] = day_number
    return redirect(url_for("auth.home"))


@bp.post("/roadmap/choose-again")
@students_only
def choose_again():
    # R9: only before day 1 is submitted; the server checks it too.
    if not roadmaps.delete_unstarted_roadmap(g.current_user["id"]):
        abort(403)
    return redirect(url_for("plan.choose"))


@bp.get("/completion")
@students_only
def completion():
    state, elsewhere = _state_or_choose()
    if elsewhere:
        return elsewhere
    # R15: only after day 10 is submitted.
    if not state["finished"]:
        return redirect(url_for("roadmap.show"))
    session.pop("just_finished_day", None)
    return render_template(
        "completion.html", state=state,
        numbers=progress.completion_numbers(state),
        mascot_line=progress.mascot_line(state),
    )


def _render(state, open_day, error=None, notice=None, typed_url=""):
    opened = state["days"][open_day - 1] if open_day else None
    just_finished = session.pop("just_finished_day", None)
    return render_template(
        "roadmap.html", state=state, opened=opened, error=error,
        notice=notice, typed_url=typed_url, just_finished=just_finished,
        mascot_line=progress.mascot_line(state, just_finished),
    )
