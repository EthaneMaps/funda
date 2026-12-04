from datetime import date

from app.matching import StudentInput, check_bursary, deadline_status
from app.models import Bursary

TODAY = date(2026, 12, 4)


def make_bursary(**overrides):
    base = dict(
        id=1, name="Test", provider="Test", description="Test",
        fields_of_study="Any", min_average=0, provinces="All",
        requires_financial_need=False, deadline=date(2027, 1, 31),
        apply_url="https://example.com",
    )
    base.update(overrides)
    return Bursary(**base)


def test_status_open_with_days_left():
    result = deadline_status(date(2026, 12, 14), TODAY)
    assert result == {"status": "open", "days_left": 10}


def test_status_closed_when_deadline_passed():
    assert deadline_status(date(2026, 10, 31), TODAY)["status"] == "closed"


def test_status_open_on_the_deadline_day():
    assert deadline_status(TODAY, TODAY) == {"status": "open", "days_left": 0}


def test_status_when_no_deadline_recorded():
    assert deadline_status(None, TODAY)["status"] == "no_deadline_recorded"


def test_student_without_matric_is_checked_on_latest_average():
    student = StudentInput(field_of_study="Education", province="Gauteng", latest_average=68)
    result = check_bursary(student, make_bursary(min_average=65), TODAY)
    assert result.eligible


def test_no_averages_gives_a_warning_not_a_rejection():
    student = StudentInput(field_of_study="Education", province="Gauteng")
    result = check_bursary(student, make_bursary(min_average=65), TODAY)
    assert result.eligible
    assert len(result.warnings) == 1