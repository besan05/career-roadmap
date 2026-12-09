"""Where a user lands after login (screens.md, "Landing after login")."""

from flask import g

from ..data import users


def endpoint_for_current_user():
    user = g.get("current_user")
    if user is None:
        return "auth.login"
    if user["role"] == users.CREATOR:
        return "creator.progress"
    # Tickets 06–09 send students with a plan to the Roadmap or Completion.
    return "plan.choose"
