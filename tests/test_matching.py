from datetime import date

from app.matching import StudentInput, check_bursary, match_student
from app.models import Bursary

TODAY = date(2026, 12, 3)


def make_bursary(**overrides):
    """A basic bursary that anyone can qualify for. Tests change one thing at a time."""
    base = dict(
        id=1,
        name="Test Bursary",
        provider="Test Provider",
        description="For testing",
        fields_of_study="Any",
        min_average=0,
        provinces="All",
        requires_financial_need=False,
        deadline=date(2027, 1, 31),
        apply_url="https://example.com",
    )
    base.update(overrides)
    return Bursary(**base)


def make_student(**overrides):
    base = dict(
        field_of_study="Computer Science",
        year_of_study=2,
        matric_average=74,
        latest_average=68,
        province="Gauteng",
        financial_need=True,
    )
    base.update(overrides)
    return StudentInput(**base)


def test_any_field_is_accepted():
    result = check_bursary(make_student(), make_bursary(fields_of_study="Any"), TODAY)
    assert result.eligible


def test_wrong_field_is_rejected():
    result = check_bursary(make_student(), make_bursary(fields_of_study="Education"), TODAY)
    assert not result.eligible


def test_field_match_ignores_capital_letters():
    result = check_bursary(make_student(), make_bursary(fields_of_study="computer science"), TODAY)
    assert result.eligible


def test_marks_below_minimum_are_rejected():
    result = check_bursary(make_student(latest_average=68), make_bursary(min_average=70), TODAY)
    assert not result.eligible


def test_latest_average_is_used_over_matric():
    student = make_student(matric_average=90, latest_average=50)
    result = check_bursary(student, make_bursary(min_average=65), TODAY)
    assert not result.eligible


def test_matric_average_is_used_when_no_varsity_marks():
    student = make_student(matric_average=74, latest_average=None)
    result = check_bursary(student, make_bursary(min_average=65), TODAY)
    assert result.eligible


def test_wrong_province_is_rejected():
    result = check_bursary(make_student(), make_bursary(provinces="Western Cape"), TODAY)
    assert not result.eligible


def test_province_in_a_list_is_accepted():
    result = check_bursary(make_student(), make_bursary(provinces="Gauteng,Western Cape"), TODAY)
    assert result.eligible


def test_financial_need_required_but_student_has_none():
    student = make_student(financial_need=False)
    result = check_bursary(student, make_bursary(requires_financial_need=True), TODAY)
    assert not result.eligible


def test_passed_deadline_is_rejected():
    result = check_bursary(make_student(), make_bursary(deadline=date(2026, 9, 30)), TODAY)
    assert not result.eligible


def test_deadline_today_is_still_open():
    result = check_bursary(make_student(), make_bursary(deadline=TODAY), TODAY)
    assert result.eligible


def test_missing_deadline_gives_a_warning_not_a_rejection():
    result = check_bursary(make_student(), make_bursary(deadline=None), TODAY)
    assert result.eligible
    assert len(result.warnings) == 1


def test_eligible_bursaries_are_listed_first():
    closed = make_bursary(id=1, name="Closed", deadline=date(2000, 1, 1))
    open_one = make_bursary(id=2, name="Open", deadline=date(2099, 1, 1))
    results = match_student(make_student(), [closed, open_one])
    assert results[0].name == "Open"