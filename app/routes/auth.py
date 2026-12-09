"""Screens 1 and 2: sign up, log in, log out (R1, R1b, R2, R3)."""

from flask import (Blueprint, redirect, render_template, request, session,
                   url_for)

from ..rules import accounts, landing

bp = Blueprint("auth", __name__)


@bp.get("/")
def home():
    """Send everyone to the screen that fits where they are."""
    return redirect(url_for(landing.endpoint_for_current_user()))


@bp.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "GET":
        return render_template("signup.html", form={}, errors={})

    form = {
        "email": request.form.get("email", ""),
        "invite_code": request.form.get("invite_code", ""),
        "consent": request.form.get("consent") == "yes",
    }
    user_id, errors = accounts.sign_up(
        form["email"], request.form.get("password", ""),
        form["invite_code"], form["consent"],
    )
    if errors:
        # What the student typed stays, except the password (design.md).
        return render_template("signup.html", form=form, errors=errors), 400

    _start_session(user_id)
    return redirect(url_for("plan.choose"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html", email="", error=None)

    email = request.form.get("email", "")
    user = accounts.log_in(email, request.form.get("password", ""))
    if user is None:
        return render_template(
            "login.html", email=email, error=accounts.LOGIN_FAILED
        ), 401

    _start_session(user["id"])
    return redirect(url_for("auth.home"))


@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


def _start_session(user_id):
    # A new session on every login, so an old cookie cannot be reused.
    session.clear()
    session["user_id"] = user_id
    # R2: stays logged in for 7 days (PERMANENT_SESSION_LIFETIME).
    session.permanent = True
