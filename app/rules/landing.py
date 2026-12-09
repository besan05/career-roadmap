"""Where a user lands after login (screens.md, "Landing after login")."""

from flask import g

from ..data import users
from . import progress


def endpoint_for_current_user():
    user = g.get("current_user")
    if user is None:
        return "auth.login"
    if user["role"] == users.CREATOR:
        return "creator.progress"
    state = progress.student_state(user["id"])
    if state is None:
        return "plan.choose"
    if state["finished"]:
        return "roadmap.completion"
    return "roadmap.show"
