"""Shared fixtures for the screen tests. Every test gets its own
throwaway database, never dev.db or prod.db (rules.md section 9)."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from app import create_app
from app.data import invites, users


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-only-not-a-secret",
        "DATABASE_PATH": str(tmp_path / "test.db"),
        # Most tests post forms directly; one test turns CSRF back on.
        "WTF_CSRF_ENABLED": False,
        "AI_MODE": "fake",
    })
    assert Path(app.config["DATABASE_PATH"]).parent == tmp_path
    result = app.test_cli_runner().invoke(args=["init-db"])
    assert result.exit_code == 0, result.output
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def query(app, sql, parameters=()):
    with closing(sqlite3.connect(app.config["DATABASE_PATH"])) as connection:
        connection.row_factory = sqlite3.Row
        return connection.execute(sql, parameters).fetchall()


def new_invite(app):
    with app.app_context():
        code = invites.generate_invite_code()
        invites.save_invite_code(code)
    return code


def new_student(app, email="test01@example.com", password="password123"):
    with app.app_context():
        return users.create_user(email, password, users.STUDENT,
                                 consented=True)


def new_creator(app, email="creator@example.com", password="password123"):
    with app.app_context():
        return users.create_user(email, password, users.CREATOR)


def log_in(client, email="test01@example.com", password="password123"):
    return client.post("/login", data={"email": email, "password": password})
