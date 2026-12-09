"""Checking plans and starting a roadmap from one (R6, R8, D65).

The same check is used for the template files and, in ticket 10, for
every plan the AI returns, so a plan is never saved without it (R6).
"""

import json
from pathlib import Path

from ..data import roadmaps

PLANS_FOLDER = Path(__file__).resolve().parents[2] / "plans"
DAY_COUNT = 10
DAY_FIELDS = ("title", "instructions", "expected_evidence")
MAX_TEXT = 2000


def check_plan(plan):
    """Return a list of problems; an empty list means the plan is valid.

    R6: a role title, a project goal (D65) and exactly 10 days, in order,
    each with a title, instructions and expected evidence.
    """
    if not isinstance(plan, dict):
        return ["The plan is not a JSON object."]
    problems = []
    for field in ("role_title", "project_goal"):
        if not _filled_text(plan.get(field)):
            problems.append(f"Missing {field}.")

    days = plan.get("days")
    if not isinstance(days, list):
        return problems + ["Missing the list of days."]
    if len(days) != DAY_COUNT:
        problems.append(f"Has {len(days)} days instead of {DAY_COUNT}.")
    for position, day in enumerate(days, start=1):
        if not isinstance(day, dict):
            problems.append(f"Day {position} is not an object.")
            continue
        if day.get("day") != position:
            problems.append(f"Day {position} is out of order.")
        for field in DAY_FIELDS:
            if not _filled_text(day.get(field)):
                problems.append(f"Day {position} is missing {field}.")
    return problems


def _filled_text(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= MAX_TEXT


def template_ids():
    return sorted(path.stem for path in PLANS_FOLDER.glob("*.json"))


def load_template(template_id):
    """Return a template's plan, or None if there is no such template."""
    # Only names from the folder listing are opened, so a form value can
    # never point at another file.
    if template_id not in template_ids():
        return None
    return json.loads(
        (PLANS_FOLDER / f"{template_id}.json").read_text(encoding="utf-8")
    )


def list_templates():
    """Every valid template, for screen 3."""
    templates = []
    for template_id in template_ids():
        plan = load_template(template_id)
        if not check_plan(plan):
            templates.append({
                "id": template_id,
                "role_title": plan["role_title"],
                "description": plan.get("description", ""),
            })
    return templates


def start_from_template(user_id, template_id):
    """Create the student's roadmap from a template.

    Returns True, or False if the template does not exist or the student
    already has a roadmap (a student has at most one).
    """
    plan = load_template(template_id)
    if plan is None or check_plan(plan):
        return False
    return roadmaps.create_roadmap(
        user_id, source="template", template_id=template_id, plan=plan
    )
