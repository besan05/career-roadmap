"""Choose a role, the Roadmap, submitting links and Completion
(tickets 06–09, 11; rules.md section 10)."""

import json

import pytest

from app.rules.plans import PLANS_FOLDER, check_plan
from conftest import log_in, new_student, query


@pytest.fixture
def student(app, client):
    new_student(app)
    log_in(client)
    return client


def start(student, template_id="junior-frontend"):
    return student.post("/choose/template", data={"template_id": template_id})


def submit(student, day, url=None):
    # Each day gets its own link by default: a repeated link is refused.
    if url is None:
        url = f"https://github.com/test01/portfolio/commit/day{day}"
    return student.post("/roadmap/submit", data={"day_number": day, "url": url})


# ---- Templates (ticket 06, R8) ----

@pytest.mark.parametrize("name", ["junior-frontend", "junior-data-analyst"])
def test_each_template_is_a_valid_plan(app, name):
    path = PLANS_FOLDER / f"{name}.json"

    result = app.test_cli_runner().invoke(args=["check-template", str(path)])

    assert result.exit_code == 0, result.output
    assert check_plan(json.loads(path.read_text(encoding="utf-8"))) == []


@pytest.mark.parametrize("change, problem", [
    (lambda plan: plan["days"].pop(), "9 days"),
    (lambda plan: plan.pop("project_goal"), "project_goal"),
    (lambda plan: plan["days"][3].pop("instructions"), "instructions"),
    (lambda plan: plan.update(role_title=" "), "role_title"),
])
def test_check_template_rejects_a_broken_plan(app, tmp_path, change, problem):
    plan = json.loads((PLANS_FOLDER / "junior-frontend.json").read_text())
    change(plan)
    path = tmp_path / "broken.json"
    path.write_text(json.dumps(plan))

    result = app.test_cli_runner().invoke(args=["check-template", str(path)])

    assert result.exit_code != 0
    assert problem in result.output


def test_choose_your_target_shows_both_templates(student):
    page = student.get("/choose")

    assert b"Junior Frontend Developer" in page.data
    assert b"Junior Data Analyst" in page.data


def test_picking_a_template_creates_a_10_day_roadmap(app, student):
    response = start(student)

    assert response.status_code == 302
    roadmap = query(app, "SELECT * FROM roadmaps")[0]
    assert roadmap["source"] == "template"
    assert roadmap["template_id"] == "junior-frontend"
    assert roadmap["project_goal"] and roadmap["started_at"]
    assert len(query(app, "SELECT * FROM roadmap_days")) == 10
    assert student.get("/").headers["Location"].endswith("/roadmap")


def test_a_second_roadmap_cannot_be_created(app, student):
    start(student)

    start(student, "junior-data-analyst")

    assert len(query(app, "SELECT * FROM roadmaps")) == 1
    assert query(app, "SELECT template_id FROM roadmaps")[0][0] == \
        "junior-frontend"


def test_an_unknown_template_is_refused(app, student):
    response = start(student, "../schema")

    assert response.status_code == 404
    assert query(app, "SELECT * FROM roadmaps") == []


# ---- Roadmap (ticket 07) ----

def test_new_roadmap_opens_on_day_1_with_days_2_to_10_locked(student):
    start(student)

    page = student.get("/roadmap").get_data(as_text=True)

    assert "Day 1 is the easiest" in page
    assert "0/10" in page
    assert page.count("Locked") == 9
    assert "Choose a different plan" in page


def test_a_locked_day_cannot_be_opened_by_typing_its_address(student):
    start(student)

    assert student.get("/roadmap/day/2").status_code == 403
    assert student.get("/roadmap/day/11").status_code == 404


def test_a_completed_day_opens_read_only_with_its_link(student):
    start(student)
    submit(student, 1, "https://github.com/test01/day-one")

    page = student.get("/roadmap/day/1").get_data(as_text=True)

    assert "https://github.com/test01/day-one" in page
    assert 'name="url"' not in page


def test_a_returning_student_lands_on_the_same_day(app, student):
    start(student)
    submit(student, 1)
    submit(student, 2)
    student.post("/logout")
    log_in(student)

    page = student.get("/", follow_redirects=True).get_data(as_text=True)

    assert "Day 3 · about 30 minutes" in page
    assert "3/10" not in page and "2/10" in page


# ---- Submitting evidence (ticket 08, R10–R13, N3, N4) ----

def test_a_valid_link_completes_the_day_and_opens_the_next(app, student):
    start(student)

    response = submit(student, 1)

    assert response.status_code == 302
    saved = query(app, "SELECT * FROM submissions")
    assert len(saved) == 1 and saved[0]["submitted_at"]
    page = student.get("/roadmap").get_data(as_text=True)
    assert "Day 2 · about 30 minutes" in page
    assert "Choose a different plan" not in page


@pytest.mark.parametrize("url", [
    "abc", "ftp://example.com", "https://", "javascript:alert(1)",
    "https://exa mple.com", "",
])
def test_an_invalid_link_is_refused_and_nothing_is_saved(app, student, url):
    start(student)

    response = submit(student, 1, url)

    assert response.status_code == 400
    assert b"Please enter a valid link" in response.data
    assert query(app, "SELECT * FROM submissions") == []


def test_a_link_for_a_locked_day_is_refused(app, student):
    start(student)

    response = submit(student, 5)

    assert response.status_code == 409
    assert query(app, "SELECT * FROM submissions") == []


def test_a_link_for_a_completed_day_is_refused(app, student):
    # N3: a completed day can never be changed.
    start(student)
    submit(student, 1, "https://github.com/test01/first")

    response = submit(student, 1, "https://github.com/test01/second")

    assert response.status_code == 409
    assert b"already submitted" in response.data
    urls = [row["url"] for row in query(app, "SELECT url FROM submissions")]
    assert urls == ["https://github.com/test01/first"]


def test_the_submission_time_comes_from_the_server(app, student):
    start(student)

    student.post("/roadmap/submit", data={
        "day_number": 1, "url": "https://github.com/x/y",
        "submitted_at": "2000-01-01T00:00:00+00:00",
    })

    assert not query(app, "SELECT submitted_at FROM submissions")[0][0] \
        .startswith("2000")


# ---- Completion (ticket 09, R15, N2) ----

def test_completion_cannot_be_reached_before_day_10(student):
    start(student)

    response = student.get("/completion")

    assert response.headers["Location"].endswith("/roadmap")


def test_after_day_10_the_student_reaches_completion(student):
    start(student)
    for day in range(1, 11):
        submit(student, day, f"https://github.com/test01/day-{day}")

    landing = student.get("/")
    page = student.get("/completion").get_data(as_text=True)

    assert landing.headers["Location"].endswith("/completion")
    assert "You finished all 10 days" in page
    assert "Days taken" in page
    # N2: nothing promises a job or an interview.
    for word in ("job", "interview", "hired", "hiring"):
        assert word not in page.lower()


def test_the_finished_roadmap_is_read_only(student):
    start(student)
    for day in range(1, 11):
        submit(student, day)

    page = student.get("/roadmap").get_data(as_text=True)

    assert 'name="url"' not in page
    assert "10/10" in page


# ---- Choose a different plan (ticket 11, R9) ----

def test_a_different_plan_can_be_chosen_before_day_1(app, student):
    start(student)

    response = student.post("/roadmap/choose-again")

    assert response.headers["Location"].endswith("/choose")
    assert query(app, "SELECT * FROM roadmaps") == []
    assert query(app, "SELECT * FROM roadmap_days") == []


def test_choosing_again_is_refused_after_day_1(app, student):
    start(student)
    submit(student, 1)

    response = student.post("/roadmap/choose-again")

    assert response.status_code == 403
    assert len(query(app, "SELECT * FROM roadmaps")) == 1
    assert len(query(app, "SELECT * FROM submissions")) == 1


# ---- Privacy (ticket 12, N1, N5) ----

def test_a_student_never_sees_another_students_roadmap(app, client):
    new_student(app, email="test01@example.com")
    new_student(app, email="test02@example.com")
    log_in(client, email="test01@example.com")
    start(client, "junior-data-analyst")
    submit(client, 1, "https://github.com/student-a/secret-work")
    client.post("/logout")

    log_in(client, email="test02@example.com")
    pages = [client.get(path, follow_redirects=True).get_data(as_text=True)
             for path in ("/", "/roadmap", "/roadmap/day/1", "/completion")]

    for page in pages:
        assert "secret-work" not in page
        assert "Junior Data Analyst</h1>" not in page


def test_the_creator_cannot_open_student_screens(app, client):
    from conftest import new_creator
    new_creator(app)
    log_in(client, email="creator@example.com")

    assert client.get("/roadmap").status_code == 403
    assert client.get("/choose").status_code == 403


def test_the_cat_celebrates_the_day_just_finished(student):
    start(student)
    submit(student, 1)

    first = student.get("/roadmap").get_data(as_text=True)
    again = student.get("/roadmap").get_data(as_text=True)

    assert "Day 1 done!" in first
    assert "Day 1 done!" not in again  # shown once only


@pytest.mark.parametrize("again", [
    "https://github.com/test01/portfolio",
    "https://GitHub.com/test01/portfolio/",
])
def test_a_link_from_an_earlier_day_is_refused(app, student, again):
    start(student)
    submit(student, 1, "https://github.com/test01/portfolio")

    response = submit(student, 2, again)

    assert response.status_code == 400
    assert b"already submitted this link on day 1" in response.data
    assert len(query(app, "SELECT * FROM submissions")) == 1


def test_a_different_link_in_the_same_repository_is_fine(app, student):
    start(student)
    submit(student, 1, "https://github.com/test01/portfolio")

    response = submit(student, 2, "https://github.com/test01/portfolio/commit/a1b2")

    assert response.status_code == 302
