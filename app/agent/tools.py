import json
from datetime import date
from typing import Optional

from sqlmodel import Session, select

from app.matching import StudentInput, deadline_status, match_student
from app.models import Bursary

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "list_bursaries",
            "description": (
                "List every bursary in the Funda database with its fields, requirements, "
                "link, and a status (open, closed, or no_deadline_recorded)."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_matches",
            "description": (
                "Check a student against every bursary. Returns two lists: "
                "you_qualify_for (bursaries the student can apply for) and "
                "you_do_not_qualify_for (with the reasons why not). Needs the student's details."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "field_of_study": {"type": "string", "description": "e.g. Computer Science, Education"},
                    "province": {"type": "string", "description": "e.g. Gauteng"},
                    "matric_average": {"type": "number", "description": "Grade 12 final average, 0-100. Optional if latest_average is given."},
                    "latest_average": {"type": "number", "description": "Most recent university average, 0-100. Leave out if they haven't started university."},
                    "financial_need": {"type": "boolean", "description": "True if the student needs financial support"},
                    "year_of_study": {"type": "integer", "description": "1 for first year, 2 for second year, etc."},
                },
                "required": ["field_of_study", "province"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_upcoming_deadlines",
            "description": (
                "List every bursary that is still open, soonest deadline first, with days_left. "
                "Also lists bursaries whose status is unknown because no deadline is recorded. "
                "Takes no arguments."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


def list_bursaries(session: Session):
    today = date.today()
    items = []
    for b in session.exec(select(Bursary)).all():
        item = b.model_dump(mode="json")
        item.update(deadline_status(b.deadline, today))
        items.append(item)
    return items


def find_matches(
    session: Session,
    field_of_study: str,
    province: str,
    matric_average: Optional[float] = None,
    latest_average: Optional[float] = None,
    financial_need: bool = True,
    year_of_study: int = 1,
):
    student = StudentInput(
        field_of_study=field_of_study,
        year_of_study=year_of_study,
        matric_average=matric_average,
        latest_average=latest_average,
        province=province,
        financial_need=financial_need,
    )
    today = date.today()
    bursaries = session.exec(select(Bursary)).all()

    qualify = []
    do_not_qualify = []
    for r in match_student(student, bursaries):
        info = deadline_status(r.deadline, today)
        base = {
            "name": r.name,
            "provider": r.provider,
            "apply_url": r.apply_url,
            "deadline": r.deadline.isoformat() if r.deadline else None,
            "deadline_status": info["status"],
            "days_left": info["days_left"],
        }
        if r.eligible:
            qualify.append({**base, "why": r.reasons_for, "warnings": r.warnings})
        else:
            do_not_qualify.append({**base, "why_not": r.reasons_against})

    return {
        "today": today.isoformat(),
        "year_of_study_used": year_of_study,
        "you_qualify_for": qualify,
        "you_do_not_qualify_for": do_not_qualify,
    }


def get_upcoming_deadlines(session: Session, **_ignored):
    """Every open bursary, soonest first. The code decides what is open, not the AI."""
    today = date.today()
    rows = session.exec(select(Bursary)).all()

    open_now = []
    for b in rows:
        info = deadline_status(b.deadline, today)
        if info["status"] == "open":
            item = b.model_dump(mode="json")
            item.update(info)
            open_now.append(item)
    open_now.sort(key=lambda item: item["days_left"])

    return {
        "today": today.isoformat(),
        "open_now_soonest_first": open_now,
        "status_unknown_no_deadline_recorded": [b.name for b in rows if b.deadline is None],
        "note": (
            "Bursaries in status_unknown_no_deadline_recorded are NOT confirmed open. "
            "Tell the student to check the provider's website."
        ),
    }


TOOLS = {
    "list_bursaries": list_bursaries,
    "find_matches": find_matches,
    "get_upcoming_deadlines": get_upcoming_deadlines,
}


def run_tool(name: str, arguments: dict, session: Session) -> str:
    """Run one tool and return the result as a JSON string for the model."""
    func = TOOLS.get(name)
    if func is None:
        return json.dumps({"error": f"Unknown tool: {name}"})
    try:
        return json.dumps(func(session, **arguments))
    except Exception as exc:  # report the problem to the model instead of crashing
        return json.dumps({"error": str(exc)})