import re
from datetime import date
from typing import List, Optional

from pydantic import field_validator
from sqlmodel import SQLModel

from app.clock import today_sa
from app.models import Bursary


class StudentInput(SQLModel):
    """What we need to know about a student to find matches."""
    field_of_study: str
    year_of_study: int = 1
    matric_average: Optional[float] = None
    latest_average: Optional[float] = None
    province: str
    financial_need: bool = True

    @field_validator("field_of_study", "province")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        """Reject empty or whitespace-only text, so a blank answer cannot match everything."""
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value


# Different names for the same course. Both the student's text and the bursary's
# fields are rewritten to the long form before they are compared.
FIELD_ALIASES = {
    "comp sci": "computer science",
    "compsci": "computer science",
    "cs": "computer science",
    "info systems": "information systems",
    "info tech": "information technology",
    "it": "information technology",
    "ict": "information technology",
    "maths": "mathematics",
    "math": "mathematics",
    "stats": "statistics",
    "econ": "economics",
}


def words(text: str) -> set:
    """Split text into a set of lowercase words.

    Punctuation is treated as a space ("Comp-Sci" and "Comp Sci" are the same), and
    known short names are expanded ("Info Systems" becomes "information systems").
    """
    cleaned = " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())
    for short, long in FIELD_ALIASES.items():
        cleaned = re.sub(rf"\b{re.escape(short)}\b", long, cleaned)
    return set(cleaned.split())


def field_is_covered(student_field: str, funded_fields: str) -> bool:
    """True if the student's field matches one of the bursary's comma separated fields.

    A funded field matches when all of its words appear in the student's field.
    "BCom Accounting" matches "Accounting", but "Science" does not match "Computer Science".
    """
    mine = words(student_field)
    for funded in funded_fields.split(","):
        funded_words = words(funded)
        if funded_words == {"any"}:
            return True
        if funded_words and funded_words <= mine:
            return True
    return False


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


def parse_years(text: str) -> Optional[List[int]]:
    """Turn the eligible_years text into a list of years, or None when any year is allowed.

    Raises ValueError for text it cannot read, so a typo in the data stops the app
    instead of quietly removing the year restriction.
    """
    cleaned = text.strip().lower()
    if cleaned == "all":
        return None
    years = []
    for part in cleaned.split(","):
        part = part.strip()
        if not part.isdigit() or int(part) < 1:
            raise ValueError(f"Cannot read eligible_years {text!r}: use 'All' or numbers like '1' or '1,2'")
        years.append(int(part))
    return years


def deadline_status(deadline: Optional[date], today: Optional[date] = None) -> dict:
    """Work out in code (not in the AI) whether a deadline is still open."""
    today = today or today_sa()
    if deadline is None:
        return {"status": "no_deadline_recorded", "days_left": None}
    days = (deadline - today).days
    if days < 0:
        return {"status": "closed", "days_left": None}
    return {"status": "open", "days_left": days}


def check_bursary(student: StudentInput, bursary: Bursary, today: Optional[date] = None) -> MatchResult:
    today = today or today_sa()
    good: List[str] = []
    bad: List[str] = []
    warn: List[str] = []

    # 1. Field of study
    if field_is_covered(student.field_of_study, bursary.fields_of_study):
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
    allowed = parse_years(bursary.eligible_years)
    if allowed is not None:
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