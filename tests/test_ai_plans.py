"""A plan from a pasted job posting (ticket 10; rules.md section 10).

The real AI is never called: Gemini and Groq are replaced with saved
answers from tests/fake_ai (rules.md section 7)."""

from pathlib import Path

import pytest

from app.ai import client as ai_client
from app.ai import planner
from conftest import log_in, new_student, query

FAKE = Path(__file__).parent / "fake_ai"
POSTING = ("Junior Backend Developer. We use Python and Flask to build REST "
           "APIs. You will write tests and deploy services.")


def saved(name):
    return (FAKE / name).read_text(encoding="utf-8")


def timeout(_prompt):
    raise ai_client.AIError("Gemini", "timeout")


def rate_limited(_prompt):
    raise ai_client.AIError("Groq", "http_error", 429)


@pytest.fixture
def student(app, client):
    app.config["AI_MODE"] = "real"
    new_student(app)
    log_in(client)
    return client


@pytest.fixture
def ai(monkeypatch):
    """Replace the two providers with lists of answers, one per call."""
    calls = {"Gemini": [], "Groq": []}

    def install(gemini, groq):
        def provider(name, answers):
            def ask(prompt):
                calls[name].append(prompt)
                answer = answers[len(calls[name]) - 1]
                return answer(prompt) if callable(answer) else answer
            return ask
        monkeypatch.setattr(ai_client, "ask_gemini", provider("Gemini", gemini))
        monkeypatch.setattr(ai_client, "ask_groq", provider("Groq", groq))
        return calls
    return install


def paste(student, posting=POSTING):
    return student.post("/choose/posting", data={"posting": posting})


def attempts(app):
    return query(app, "SELECT posting_attempts FROM users")[0][0]


def test_a_valid_plan_is_saved_with_the_posting(app, student, ai):
    calls = ai([saved("good_plan.json")], [])

    response = paste(student)

    assert response.status_code == 302
    roadmap = query(app, "SELECT * FROM roadmaps")[0]
    assert roadmap["source"] == "posting"
    assert roadmap["role_title"] == "Junior Backend Developer"
    assert roadmap["job_posting"] == POSTING
    assert len(query(app, "SELECT * FROM roadmap_days")) == 10
    assert attempts(app) == 1
    assert len(calls["Gemini"]) == 1 and calls["Groq"] == []
    page = student.get("/roadmap").get_data(as_text=True)
    assert "plan made from your job posting" in page
    assert "View job posting" in page


def test_a_plan_inside_markdown_fences_is_still_read(app, student, ai):
    ai([saved("good_plan_in_fences.txt")], [])

    assert paste(student).status_code == 302


def test_only_the_posting_and_instructions_are_sent(app, student, ai):
    # N7: never the email, a name or progress.
    calls = ai([saved("good_plan.json")], [])

    paste(student)

    prompt = calls["Gemini"][0]
    assert POSTING in prompt
    assert "test01@example.com" not in prompt
    assert prompt.startswith(planner.PROMPT_PATH.read_text()[:60])


@pytest.mark.parametrize("broken", [
    "broken_9_days.json", "broken_no_goal.json", "broken_not_json.txt",
])
def test_a_broken_plan_is_retried_then_the_backup_is_used(app, student, ai,
                                                          broken):
    calls = ai([saved(broken), saved(broken)], [saved("good_plan.json")])

    response = paste(student)

    assert response.status_code == 302
    assert len(calls["Gemini"]) == 2 and len(calls["Groq"]) == 1
    assert len(query(app, "SELECT * FROM roadmap_days")) == 10
    assert attempts(app) == 1  # counted once, not three times


def test_when_every_try_is_broken_the_templates_are_shown(app, student, ai):
    ai([saved("broken_9_days.json")] * 2, [saved("broken_no_goal.json")])

    response = paste(student)

    assert response.status_code == 503
    assert b"Start now with a ready-made role" in response.data
    assert b"Use this plan" in response.data
    assert query(app, "SELECT * FROM roadmaps") == []
    # The AI answered, so the try counts (D57).
    assert attempts(app) == 1
    # The pasted text stays in the box.
    assert POSTING.encode() in response.data


def test_timeouts_and_outages_do_not_use_a_try(app, student, ai):
    ai([timeout, timeout], [rate_limited])

    response = paste(student)

    assert response.status_code == 503
    assert b"Your tries were not used" in response.data
    assert attempts(app) == 0
    assert query(app, "SELECT * FROM roadmaps") == []


def test_gemini_down_still_gets_a_plan_from_the_backup(app, student, ai):
    ai([timeout, timeout], [saved("good_plan.json")])

    assert paste(student).status_code == 302
    assert attempts(app) == 1


def test_a_refusal_saves_nothing_and_uses_a_try(app, student, ai):
    calls = ai([saved("refusal.json")], [])

    response = paste(student, "Registered nurse needed for night shifts.")

    assert response.status_code == 422
    assert b"look like an IT job posting" in response.data
    assert query(app, "SELECT * FROM roadmaps") == []
    assert attempts(app) == 1
    assert calls["Groq"] == []


def test_after_3_counted_tries_only_templates_are_offered(app, student, ai):
    calls = ai([saved("refusal.json")] * 3, [])
    for _ in range(3):
        paste(student, "hello")

    page = student.get("/choose").get_data(as_text=True)
    response = paste(student)

    assert "used all 3 posting tries" in page
    assert 'name="posting"' not in page
    assert response.status_code == 400
    assert len(calls["Gemini"]) == 3  # the 4th was never sent
    assert attempts(app) == 3


@pytest.mark.parametrize("posting, message", [
    ("   ", b"Paste the job posting first"),
    ("x" * 6001, b"This posting is too long"),
])
def test_empty_and_too_long_postings_are_refused_before_any_call(
        app, student, ai, posting, message):
    calls = ai([], [])

    response = paste(student, posting)

    assert response.status_code == 400
    assert message in response.data
    assert calls == {"Gemini": [], "Groq": []}
    assert attempts(app) == 0


def test_a_student_with_a_plan_cannot_make_a_second_one(app, student, ai):
    calls = ai([saved("good_plan.json")] * 2, [])
    paste(student)

    paste(student)

    assert len(calls["Gemini"]) == 1
    assert len(query(app, "SELECT * FROM roadmaps")) == 1


def test_the_choose_screen_shows_tries_and_the_counter(student):
    page = student.get("/choose").get_data(as_text=True)

    assert "Paste a job posting" in page
    assert "3 of 3" in page
    assert "/ 6,000 characters" in page


def test_fake_mode_never_calls_a_real_ai(app, client, monkeypatch):
    # tools.md: local work runs with AI_MODE=fake and needs no key.
    def forbidden(_prompt):
        raise AssertionError("a real AI was called")
    monkeypatch.setattr(ai_client, "ask_gemini", forbidden)
    monkeypatch.setattr(ai_client, "ask_groq", forbidden)
    new_student(app)
    log_in(client)

    response = paste(client)

    assert response.status_code == 302
    assert query(app, "SELECT source FROM roadmaps")[0][0] == "posting"


def test_fake_mode_refuses_a_non_it_posting(app, client):
    new_student(app)
    log_in(client)

    response = paste(client, "Registered nurse for night shifts.")

    assert response.status_code == 422
    assert query(app, "SELECT * FROM roadmaps") == []


def test_a_goal_that_repeats_by_day_10_is_cleaned(app, student, ai):
    import json
    plan = json.loads(saved("good_plan.json"))
    plan["project_goal"] = ("By day 10, you will have built a tested "
                            "task API, deployed online.")
    ai([json.dumps(plan)], [])

    paste(student)

    goal = query(app, "SELECT project_goal FROM roadmaps")[0][0]
    assert goal == "A tested task API, deployed online."
