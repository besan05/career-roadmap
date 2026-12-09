"""Screen 3: Choose your target. Filled in by tickets 06 and 10."""

from flask import Blueprint, render_template

from .guard import students_only

bp = Blueprint("plan", __name__)


@bp.get("/choose")
@students_only
def choose():
    return render_template(
        "placeholder.html", heading="Let's build your plan",
        message="Choosing a role arrives in ticket 06.",
    )
