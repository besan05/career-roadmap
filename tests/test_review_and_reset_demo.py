"""mark-reviewed and reset-demo (ticket 14, R18, D51, N3)."""

from app.data import users
from conftest import log_in, new_student, query


def finish_ten_days(client):
    client.post("/choose/template", data={"template_id": "junior-frontend"})
    for day in range(1, 11):
        client.post("/roadmap/submit", data={
            "day_number": day, "url": f"https://github.com/x/y/commit/{day}"})


def test_a_finished_student_can_be_marked_reviewed_once(app, client):
    new_student(app)
    log_in(client)
    finish_ten_days(client)
    runner = app.test_cli_runner()

    first = runner.invoke(args=["mark-reviewed", "test01@example.com"])
    second = runner.invoke(args=["mark-reviewed", "test01@example.com"])

    assert first.exit_code == 0, first.output
    assert query(app, "SELECT reviewed_at FROM roadmaps")[0][0]
    assert second.exit_code != 0 and "already" in second.output


def test_mark_reviewed_refuses_an_unfinished_student(app, client):
    new_student(app)
    log_in(client)
    client.post("/choose/template", data={"template_id": "junior-frontend"})

    result = app.test_cli_runner().invoke(
        args=["mark-reviewed", "test01@example.com"])

    assert result.exit_code != 0
    assert query(app, "SELECT reviewed_at FROM roadmaps")[0][0] is None


def test_reset_demo_clears_only_the_demo_student(app):
    new_student(app, email="test01@example.com")
    with app.app_context():
        users.create_user("demo@example.com", "password123", users.STUDENT,
                          is_demo=True, consented=True)
    real, demo = app.test_client(), app.test_client()
    log_in(real, email="test01@example.com")
    log_in(demo, email="demo@example.com")
    real.post("/choose/template", data={"template_id": "junior-frontend"})
    real.post("/roadmap/submit", data={"day_number": 1,
                                       "url": "https://github.com/real/work"})
    demo.post("/choose/template", data={"template_id": "junior-frontend"})
    demo.post("/roadmap/submit", data={"day_number": 1,
                                       "url": "https://github.com/demo/work"})

    result = app.test_cli_runner().invoke(args=["reset-demo"])

    assert result.exit_code == 0, result.output
    # N3: the real student's plan and link are untouched.
    assert len(query(app, "SELECT * FROM roadmaps")) == 1
    urls = [row[0] for row in query(app, "SELECT url FROM submissions")]
    assert urls == ["https://github.com/real/work"]
    assert demo.get("/").headers["Location"].endswith("/choose")


def test_reset_demo_refuses_when_there_is_no_demo_student(app):
    result = app.test_cli_runner().invoke(args=["reset-demo"])

    assert result.exit_code != 0
