from datetime import date

from app.matching import StudentInput, check_bursary
from app.models import Bursary

TODAY = date(2026, 8, 15)


def make_bursary(**overrides):
    base = dict(
        id=1, name="Test", provider="Test", description="Test",
        fields_of_study="Any", min_average=0, provinces="All",
        eligible_years="All", requires_financial_need=False,
        deadline=date(2027, 1, 31), apply_url="https://example.com",
    )
    base.update(overrides)
    return Bursary(**base)


def make_student(year):
    return StudentInput(field_of_study="Economics", year_of_study=year,
                        latest_average=75, province="Gauteng")


def test_first_year_only_bursary_accepts_first_year():
    assert check_bursary(make_student(1), make_bursary(eligible_years="1"), TODAY).eligible


def test_first_year_only_bursary_rejects_second_year():
    assert not check_bursary(make_student(2), make_bursary(eligible_years="1"), TODAY).eligible


def test_a_list_of_years_is_supported():
    bursary = make_bursary(eligible_years="1,2")
    assert check_bursary(make_student(2), bursary, TODAY).eligible
    assert not check_bursary(make_student(3), bursary, TODAY).eligible