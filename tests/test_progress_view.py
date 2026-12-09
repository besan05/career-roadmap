"""The creator's Progress view (ticket 13; R16, N1, N5, D51)."""

from conftest import log_in, new_creator, new_student, query


def creator_client(app, client):
    new_creator(app)
    log_in(client, email="creator@example.com")
    return client


def test_empty_state_when_no_one_has_signed_up(app, client):
    page = creator_client(app, client).get("/progress").get_data(as_text=True)

    assert "No students yet" in page


def test_every_student_and_link_appears_and_demo_is_not_counted(app, client):
    from app.data import users
    new_student(app, email="test01@example.com")
    with app.app_context():
        users.create_user("demo@example.com", "password123", users.STUDENT,
                          is_demo=True, consented=True)
    student = app.test_client()
    log_in(student, email="test01@example.com")
    student.post("/choose/template", data={"template_id": "junior-frontend"})
    student.post("/roadmap/submit", data={
        "day_number": 1, "url": "https://github.com/test01/day-one"})

    page = creator_client(app, client).get("/progress").get_data(as_text=True)

    assert "test01@example.com" in page
    assert "demo@example.com" in page and "Demo</span>" in page
    assert "Day 2 of 10" in page
    assert "https://github.com/test01/day-one" in page
    # Signed up counts 1, not 2: the Demo Student is left out (D51).
    assert "<span>Signed up</span><strong>1</strong>" in page


def test_the_progress_view_has_no_buttons_that_change_anything(app, client):
    new_student(app)
    page = creator_client(app, client).get("/progress").get_data(as_text=True)

    # The only form on the page is Log out.
    assert page.count("<form") == 1
    assert 'action="/logout"' in page


def test_students_cannot_open_it(app, client):
    new_student(app)
    log_in(client)

    assert client.get("/progress").status_code == 403
