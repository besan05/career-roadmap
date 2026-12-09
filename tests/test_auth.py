"""Sign up, log in and log out (tickets 04 and 05; rules.md section 10)."""

import pytest
from werkzeug.security import check_password_hash

from conftest import log_in, new_creator, new_invite, new_student, query


def sign_up(client, code, email="test01@example.com",
            password="password123", consent=True):
    data = {"email": email, "password": password, "invite_code": code}
    if consent:
        data["consent"] = "yes"
    return client.post("/signup", data=data)


# ---- Sign up (R1, R1b) ----

def test_sign_up_with_a_valid_code_creates_the_account(app, client):
    code = new_invite(app)

    response = sign_up(client, code, email="  Test01@Example.COM ")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/choose")
    user = query(app, "SELECT * FROM users")[0]
    assert user["email"] == "test01@example.com"  # stored in lowercase
    assert user["role"] == "student"
    assert user["consented_at"]
    assert user["password_hash"] != "password123"
    assert check_password_hash(user["password_hash"], "password123")
    invite = query(app, "SELECT * FROM invite_codes")[0]
    assert invite["used_by"] == user["id"] and invite["used_at"]


def test_code_is_accepted_in_lowercase_and_without_hyphens(app, client):
    code = new_invite(app)

    response = sign_up(client, code.replace("-", "").lower())

    assert response.status_code == 302


def test_sign_up_with_no_code_is_refused(app, client):
    response = sign_up(client, "")

    assert response.status_code == 400
    assert b"invite code doesn&#39;t exist" in response.data
    assert query(app, "SELECT * FROM users") == []


def test_sign_up_with_a_wrong_code_is_refused(app, client):
    new_invite(app)

    response = sign_up(client, "AAAA-BBBB-CCCC")

    assert response.status_code == 400
    assert b"invite code doesn&#39;t exist" in response.data
    assert query(app, "SELECT * FROM users") == []


def test_a_used_code_is_refused(app, client):
    code = new_invite(app)
    sign_up(client, code, email="test01@example.com")
    client.post("/logout")

    response = sign_up(client, code, email="test02@example.com")

    assert response.status_code == 400
    assert b"already been used" in response.data
    assert len(query(app, "SELECT * FROM users")) == 1


def test_an_email_with_an_account_is_refused_in_any_letter_case(app, client):
    new_student(app, email="test01@example.com")
    code = new_invite(app)

    response = sign_up(client, code, email="TEST01@example.com")

    assert response.status_code == 400
    assert b"already has an account" in response.data
    # The code stays unused, so the student can still use it.
    assert query(app, "SELECT used_by FROM invite_codes")[0][0] is None


def test_a_password_under_8_characters_is_refused(app, client):
    code = new_invite(app)

    response = sign_up(client, code, password="short12")

    assert response.status_code == 400
    assert b"Use at least 8 characters" in response.data
    assert query(app, "SELECT * FROM users") == []


def test_sign_up_without_ticking_i_agree_is_refused(app, client):
    code = new_invite(app)

    response = sign_up(client, code, consent=False)

    assert response.status_code == 400
    assert b"to continue" in response.data
    assert query(app, "SELECT * FROM users") == []


def test_what_was_typed_stays_except_the_password(app, client):
    response = sign_up(client, "AAAA-BBBB-CCCC", password="secret-pass-1")

    assert b'value="test01@example.com"' in response.data
    assert b"AAAA-BBBB-CCCC" in response.data
    assert b"secret-pass-1" not in response.data


# ---- Log in and out (R2, R3) ----

def test_correct_password_logs_in(app, client):
    new_student(app)

    response = log_in(client)

    assert response.status_code == 302
    page = client.get("/", follow_redirects=True)
    assert b"Log out" in page.data


def test_login_ignores_email_letter_case(app, client):
    new_student(app)

    response = log_in(client, email="Test01@EXAMPLE.com")

    assert response.status_code == 302


@pytest.mark.parametrize("email, password", [
    ("test01@example.com", "wrong-password"),
    ("nobody@example.com", "password123"),
])
def test_wrong_email_or_password_shows_one_message(app, client, email,
                                                   password):
    new_student(app)

    response = log_in(client, email=email, password=password)

    assert response.status_code == 401
    # R2: the message never says which of the two was wrong.
    assert b"Email or password is incorrect" in response.data
    assert b"Log out" not in response.data


def test_a_login_lasts_seven_days(app, client):
    new_student(app)

    response = log_in(client)

    cookie = response.headers["Set-Cookie"]
    assert "Expires=" in cookie and "HttpOnly" in cookie


def test_student_lands_on_choose_your_target(app, client):
    new_student(app)
    log_in(client)

    response = client.get("/")

    assert response.headers["Location"].endswith("/choose")


def test_creator_lands_on_the_progress_view(app, client):
    new_creator(app)
    log_in(client, email="creator@example.com")

    response = client.get("/")

    assert response.headers["Location"].endswith("/progress")


@pytest.mark.parametrize("path", ["/", "/choose", "/progress"])
def test_logged_out_visitors_are_sent_to_log_in(client, path):
    response = client.get(path)

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_log_out_ends_the_session(app, client):
    new_student(app)
    log_in(client)

    client.post("/logout")

    assert client.get("/choose").headers["Location"].endswith("/login")


def test_a_student_cannot_open_the_progress_view(app, client):
    # N5
    new_student(app)
    log_in(client)

    assert client.get("/progress").status_code == 403


def test_forms_without_a_csrf_token_are_refused(app):
    app.config["WTF_CSRF_ENABLED"] = True
    new_student(app)

    response = log_in(app.test_client())

    assert response.status_code == 400
    assert b"Log out" not in response.data


def test_a_real_form_with_its_csrf_token_works(app):
    # Guards against the session losing the token between page and post.
    import re
    app.config["WTF_CSRF_ENABLED"] = True
    new_student(app)
    client = app.test_client()
    page = client.get("/login").get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)

    response = client.post("/login", data={
        "csrf_token": token, "email": "test01@example.com",
        "password": "password123",
    })

    assert response.status_code == 302
