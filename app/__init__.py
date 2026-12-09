"""Career Roadmap: the Flask app factory."""

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, g, render_template
from flask_wtf import CSRFProtect
from flask_wtf.csrf import CSRFError

from .cli import register_commands

PROJECT_ROOT = Path(__file__).resolve().parent.parent

csrf = CSRFProtect()


def create_app(test_config=None):
    """Build the app.

    Tests pass test_config with their own DATABASE_PATH, so they never
    touch dev.db or prod.db (rules.md section 9).
    """
    # Loaded explicitly because PythonAnywhere's web app does not go
    # through `flask run`, which would load .env on its own.
    load_dotenv(PROJECT_ROOT / ".env")

    app = Flask(__name__)
    # Secrets come from environment variables only (rules.md section 6).
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        DATABASE_PATH=os.environ.get("DATABASE_PATH"),
        APP_ENV=os.environ.get("APP_ENV", "dev"),
        # tools.md: "fake" uses saved answers, "real" calls Gemini and Groq.
        AI_MODE=os.environ.get("AI_MODE", "fake"),
        # R2: a login lasts 7 days or until Log out.
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config is not None:
        app.config.update(test_config)

    _check_required_config(app)
    app.config["DATABASE_PATH"] = _resolve_database_path(
        app.config["DATABASE_PATH"]
    )

    # Every form has CSRF protection (rules.md section 6).
    csrf.init_app(app)
    register_commands(app)

    if app.config["APP_ENV"] == "production":
        # The live site is HTTPS only, so the cookie never travels in clear.
        app.config["SESSION_COOKIE_SECURE"] = True

    _register_screens(app)
    _register_error_pages(app)

    return app


def _register_screens(app):
    from .routes import auth, creator, guard, plan, roadmap

    app.before_request(guard.load_current_user)

    @app.context_processor
    def current_user_in_templates():
        from .rules.progress import MASCOT_NAME
        return {"current_user": g.get("current_user"),
                "mascot_name": MASCOT_NAME}

    for blueprint in (auth.bp, plan.bp, roadmap.bp, creator.bp):
        app.register_blueprint(blueprint)


def _register_error_pages(app):
    """Students never see a stack trace (rules.md section 8)."""

    def error_page(heading, message, status):
        return render_template(
            "error.html", heading=heading, message=message
        ), status

    @app.errorhandler(CSRFError)
    def form_expired(_error):
        return error_page(
            "This form has expired",
            "Nothing was saved. Go back, reload the page and try again.",
            400,
        )

    @app.errorhandler(403)
    def not_allowed(_error):
        return error_page(
            "This page isn't for your account",
            "Go back to your own page and carry on from there.",
            403,
        )

    @app.errorhandler(404)
    def not_found(_error):
        return error_page(
            "Page not found",
            "This address doesn't exist. Go back to your plan.",
            404,
        )

    @app.errorhandler(500)
    def server_error(_error):
        return error_page(
            "Something went wrong on our side",
            "Your work is safe. Try again in a minute.",
            500,
        )


def _check_required_config(app):
    for name in ("SECRET_KEY", "DATABASE_PATH"):
        if not app.config.get(name):
            raise RuntimeError(
                f"{name} is not set. Copy .env.example to .env "
                "and fill in the values."
            )


def _resolve_database_path(database_path):
    """Make a relative path relative to the project folder, not to
    wherever the app happens to be started from, and create its folder
    (instance/) if it is missing."""
    path = Path(database_path)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)
