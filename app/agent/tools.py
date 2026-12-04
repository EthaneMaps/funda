import json
from datetime import date, timedelta
from typing import Optional

from sqlmodel import Session, select

from app.matching import StudentInput, match_student
from app.models import Bursary

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "list_bursaries",
            "description": "List every bursary in the Funda database with its fields, requirements, deadline and link.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_matches",
            "description": (
                "Check a student against every bursary and return, for each one, "
                "whether they are eligible and the reasons. Needs the student's details."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "field_of_study": {"type": "string", "description": "e.g. Computer Science, Education"},
                    "matric_average": {"type": "number", "description": "Grade 12 final average, 0-100"},
                    "latest_average": {"type": "number", "description": "Most recent university average, 0-100. Leave out if none."},
                    "province": {"type": "string", "description": "e.g. Gauteng"},
                    "financial_need": {"type": "boolean", "description": "True if the student needs financial support"},
                    "year_of_study": {"type": "integer", "description": "1 for first year, 2 for second year, etc."},
                },
                "required": ["field_of_study", "matric_average", "province"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_upcoming_deadlines",
            "description": "List bursaries whose deadline has not passed yet, soonest first.",
            "parameters": {
                "type": "object",
                "properties": {
                    "within_days": {"type": "integer", "description": "Only include deadlines within this many days. Default 365."},
                },
            },
        },
    },
]


def list_bursaries(session: Session):
    rows = session.exec(select(Bursary)).all()
    return [b.model_dump(mode="json") for b in rows]


def find_matches(
    session: Session,
    field_of_study: str,
    matric_average: float,
    province: str,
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
    bursaries = session.exec(select(Bursary)).all()
    return [r.model_dump(mode="json") for r in match_student(student, bursaries)]


def get_upcoming_deadlines(session: Session, within_days: int = 365):
    today = date.today()
    cutoff = today + timedelta(days=within_days)
    rows = session.exec(select(Bursary)).all()
    open_ones = [b for b in rows if b.deadline and today <= b.deadline <= cutoff]
    open_ones.sort(key=lambda b: b.deadline)
    no_deadline = [b.name for b in rows if b.deadline is None]
    return {
        "today": today.isoformat(),
        "upcoming": [b.model_dump(mode="json") for b in open_ones],
        "no_deadline_recorded": no_deadline,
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