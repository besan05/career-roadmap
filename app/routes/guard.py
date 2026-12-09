"""Who may open which page (R2, N5)."""

from functools import wraps

from flask import abort, g, redirect, request, session, url_for

from ..data import users

# R2: a logged-out visitor can open only these pages.
PUBLIC_ENDPOINTS = {"auth.login", "auth.signup", "static"}


def load_current_user():
    """Runs before every request: finds the logged-in user, and sends a
    logged-out visitor to Log in from any page that is not public."""
    user_id = session.get("user_id")
    g.current_user = users.get_user_by_id(user_id) if user_id else None
    if user_id and g.current_user is None:
        # The account no longer exists: forget the old login.
        session.pop("user_id", None)

    if g.current_user is None and request.endpoint not in PUBLIC_ENDPOINTS:
        return redirect(url_for("auth.login"))
    return None


def students_only(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.current_user["role"] != users.STUDENT:
            abort(403)
        return view(*args, **kwargs)
    return wrapper


def creator_only(view):
    # N5: every creator page checks the role first (rules.md 6).
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.current_user["role"] != users.CREATOR:
            abort(403)
        return view(*args, **kwargs)
    return wrapper
