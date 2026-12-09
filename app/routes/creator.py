"""Screen 6: Progress view, creator only (N5)."""

from flask import Blueprint, render_template

from .guard import creator_only

bp = Blueprint("creator", __name__)


@bp.get("/progress")
@creator_only
def progress():
    return render_template(
        "placeholder.html", heading="Test progress",
        message="The progress view arrives in a later ticket.",
    )
