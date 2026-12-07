from datetime import date
from typing import List, Optional

from sqlmodel import SQLModel

from app.models import Bursary


class StudentInput(SQLModel):
    """What we need to know about a student to find matches."""
    field_of_study: str
    year_of_study: int = 1
    matric_average: Optional[float] = None
    latest_average: Optional[float] = None
    province: str
    financial_need: bool = True


class MatchResult(SQLModel):
    """The verdict for one bursary, with the reasons."""
    bursary_id: Optional[int] = None
    name: str
    provider: str
    apply_url: str
    description: str = ""
    deadline: Optional[date] = None
    eligible: bool
    reasons_for: List[str] = []
    reasons_against: List[str] = []
    warnings: List[str] = []


def deadline_status(deadline: Optional[date], today: Optional[date] = None) -> dict:
    """Work out in code (not in the AI) whether a deadline is still open."""
    today = today or date.today()
    if deadline is None:
        return {"status": "no_deadline_recorded", "days_left": None}
    days = (deadline - today).days
    if days < 0:
        return {"status": "closed", "days_left": None}
    return {"status": "open", "days_left": days}


def check_bursary(student: StudentInput, bursary: Bursary, today: Optional[date] = None) -> MatchResult:
    today = today or date.today()
    good: List[str] = []
    bad: List[str] = []
    warn: List[str] = []

    # 1. Field of study
    wanted = [f.strip().lower() for f in bursary.fields_of_study.split(",")]
    mine = student.field_of_study.strip().lower()
    if "any" in wanted or any(f in mine or mine in f for f in wanted):
        good.append("Your field of study is covered")
    else:
        bad.append(f"Your field ({student.field_of_study}) isn't one of the funded fields")

    # 2. Marks (use the most recent varsity average if they have one)
    mark = student.latest_average if student.latest_average is not None else student.matric_average
    if bursary.min_average > 0:
        if mark is None:
            warn.append(f"Needs a {bursary.min_average}% average, but no average was given")
        elif mark >= bursary.min_average:
            good.append(f"Your average ({mark}%) meets the {bursary.min_average}% minimum")
        else:
            bad.append(f"Your average ({mark}%) is below the {bursary.min_average}% minimum")

    # 3. Province
    provinces = [p.strip().lower() for p in bursary.provinces.split(",")]
    if "all" in provinces or student.province.strip().lower() in provinces:
        good.append("Open to your province")
    else:
        bad.append(f"Not open to students in {student.province}")

    # 4. Year of study
    years_text = bursary.eligible_years.strip().lower()
    if years_text != "all":
        allowed = [int(y) for y in years_text.split(",") if y.strip().isdigit()]
        if allowed:
            if student.year_of_study in allowed:
                good.append("Open to your year of study")
            else:
                years = ", ".join(str(y) for y in allowed)
                bad.append(f"Only open to year {years} students (you are in year {student.year_of_study})")

    # 5. Financial need
    if bursary.requires_financial_need and not student.financial_need:
        bad.append("This bursary is for students with financial need")

    # 6. Deadline
    if bursary.deadline is None:
        warn.append("No deadline recorded, check the website")
    elif bursary.deadline < today:
        bad.append(f"Deadline passed on {bursary.deadline}")
    else:
        good.append(f"Still open until {bursary.deadline}")

    return MatchResult(
        bursary_id=bursary.id,
        name=bursary.name,
        provider=bursary.provider,
        apply_url=bursary.apply_url,
        description=bursary.description,
        deadline=bursary.deadline,
        eligible=len(bad) == 0,
        reasons_for=good,
        reasons_against=bad,
        warnings=warn,
    )


def match_student(student: StudentInput, bursaries: List[Bursary]) -> List[MatchResult]:
    results = [check_bursary(student, b) for b in bursaries]
    # Eligible ones first
    return sorted(results, key=lambda r: not r.eligible)