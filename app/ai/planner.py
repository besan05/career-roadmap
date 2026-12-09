"""A 10-day plan from a pasted job posting (R5–R7, D57, D58, D69, D70).

Order of tries (rules.md 7): Gemini, Gemini once more, then the backup
model through Groq once. Every answer passes the same check (R6) before
anything is saved; the student never sees raw AI output.
"""

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path

from flask import current_app

from . import client
from ..rules.plans import check_plan

PROMPT_PATH = Path(__file__).with_name("prompt.txt")
FAKE_ANSWERS = Path(__file__).resolve().parents[2] / "tests" / "fake_ai"

log = logging.getLogger(__name__)

PLAN = "plan"
REFUSED = "refused"
FAILED = "failed"


@dataclass
class Outcome:
    result: str          # PLAN, REFUSED or FAILED
    plan: dict = None
    # D57: a try counts only when an AI answered (a plan, a broken plan or
    # a refusal). Timeouts, outages and rate limits never count.
    answered: bool = False


def build_prompt(posting):
    # N7: only the instructions and the posting text are ever sent.
    return PROMPT_PATH.read_text(encoding="utf-8").replace("{posting}", posting)


def plan_from_posting(posting):
    if current_app.config.get("AI_MODE", "fake") != "real":
        tries = [("Fake AI", _fake_answer)]
    else:
        tries = [
            ("Gemini", client.ask_gemini),
            ("Gemini", client.ask_gemini),   # R6: asked once more
            ("Groq", client.ask_groq),       # R7, D69, D70: the backup
        ]

    prompt = build_prompt(posting)
    answered = False
    for provider, ask in tries:
        try:
            text = ask(prompt)
        except client.AIError as error:
            # rules.md 8: logged without the posting, a key or the answer.
            log.warning("AI try failed: %s", error)
            continue

        answered = True
        answer = _parse(text)
        if isinstance(answer, dict) and answer.get("refusal"):
            # D58: not an IT job posting. Nothing is saved.
            return Outcome(REFUSED, answered=True)
        plan = _normalise(answer)
        problems = check_plan(plan)
        if not problems:
            return Outcome(PLAN, plan=plan, answered=True)
        log.warning("%s returned a plan that failed the check: %s",
                    provider, "; ".join(problems[:3]))
    return Outcome(FAILED, answered=answered)


def _parse(text):
    """Read the JSON object in an answer, even if wrapped in ``` fences."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except ValueError:
        return None


GOAL_OPENING = re.compile(
    r"^\s*by (the end of )?day 10,?\s*(you will|you'll) have( built)?\s*",
    re.IGNORECASE,
)


def _normalise(answer):
    """Accept "day": "3" as 3, and drop a "By day 10, you will have"
    opening from the goal, because the Roadmap already shows that label.
    Everything else is left for the check."""
    if isinstance(answer, dict) and isinstance(answer.get("project_goal"), str):
        goal = GOAL_OPENING.sub("", answer["project_goal"]).strip()
        answer["project_goal"] = goal[:1].upper() + goal[1:]
    if not isinstance(answer, dict) or not isinstance(answer.get("days"), list):
        return answer
    for day in answer["days"]:
        if isinstance(day, dict) and isinstance(day.get("day"), str) \
                and day["day"].strip().isdigit():
            day["day"] = int(day["day"])
    return answer


def _fake_answer(prompt):
    """AI_MODE=fake: saved answers, so local work never calls a real AI
    or needs a key (tools.md). Short or non-IT text gets the refusal.
    FAKE_AI_DELAY (seconds, dev only) makes it feel like a real call."""
    import os
    import time
    time.sleep(float(os.environ.get("FAKE_AI_DELAY", "0") or 0))
    posting = prompt.rsplit("<<<POSTING", 1)[-1]
    posting = posting.rsplit("POSTING>>>", 1)[0].lower()
    is_it = any(word in posting for word in (
        "developer", "engineer", "software", "data", "python", "web",
        "frontend", "backend", "ai ", "machine learning", "it ", "qa",
    ))
    name = "good_plan.json" if is_it else "refusal.json"
    return (FAKE_ANSWERS / name).read_text(encoding="utf-8")
