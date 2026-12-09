"""Screen 3: Choose your target (R4–R9). The posting option is ticket 10."""

from flask import (Blueprint, abort, g, redirect, render_template, request,
                   url_for)

from ..rules import plans, progress
from .guard import students_only

bp = Blueprint("plan", __name__)


@bp.get("/choose")
@students_only
def choose():
    # A student has at most one plan: with one, the Roadmap opens instead.
    if progress.student_state(g.current_user["id"]) is not None:
        return redirect(url_for("auth.home"))
    return render_template("choose.html", templates=plans.list_templates())


@bp.post("/choose/template")
@students_only
def use_template():
    template_id = request.form.get("template_id", "")
    if plans.load_template(template_id) is None:
        abort(404)
    # False only if the student already has a plan; either way the
    # student goes to the screen that fits where they are.
    plans.start_from_template(g.current_user["id"], template_id)
    return redirect(url_for("auth.home"))
