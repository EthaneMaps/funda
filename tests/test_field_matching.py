from datetime import date

import pytest
from pydantic import ValidationError

from app.matching import StudentInput, check_bursary
from app.models import Bursary

TODAY = date(2026, 12, 7)


def make_bursary(fields):
    return Bursary(
        id=1, name="Test", provider="Test", description="Test",
        fields_of_study=fields, min_average=0, provinces="All",
        requires_financial_need=False, deadline=date(2027, 1, 31),
        apply_url="https://example.com",
    )


def eligible(field, fields_of_study):
    student = StudentInput(field_of_study=field, province="Gauteng", latest_average=70)
    return check_bursary(student, make_bursary(fields_of_study), TODAY).eligible


def test_exact_field_matches():
    assert eligible("Computer Science", "Computer Science,Law")


def test_degree_name_containing_the_field_matches():
    assert eligible("BCom Accounting", "Accounting,Finance")


def test_extra_words_in_the_students_field_still_match():
    assert eligible("Mechanical Engineering", "Engineering")


def test_a_single_shared_word_is_not_enough():
    # "Science" is only part of "Computer Science", so it must not qualify
    assert not eligible("Science", "Computer Science,Law")


def test_a_letter_or_fragment_does_not_match():
    assert not eligible("a", "Computer Science,Law")
    assert not eligible("Comp", "Computer Science,Law")


def test_capital_letters_and_extra_spaces_are_ignored():
    assert eligible("  computer   SCIENCE ", "Computer Science")


def test_any_still_accepts_every_field():
    assert eligible("Fashion Design", "Any")


def test_blank_field_is_rejected_when_building_the_student():
    with pytest.raises(ValidationError):
        StudentInput(field_of_study="", province="Gauteng")
    with pytest.raises(ValidationError):
        StudentInput(field_of_study="   ", province="Gauteng")


def test_blank_province_is_rejected_when_building_the_student():
    with pytest.raises(ValidationError):
        StudentInput(field_of_study="Law", province="")


@pytest.mark.parametrize("typed, funded", [
    ("Info Systems", "Information Systems"),
    ("Information Systems", "Info Systems"),
    ("Comp Sci", "Computer Science"),
    ("CS", "Computer Science,Law"),
    ("IT", "Information Technology"),
    ("Info Tech", "Information Technology"),
    ("Maths", "Mathematics"),
    ("Stats", "Statistics"),
    ("Econ", "Economics"),
    ("BSc Comp-Sci", "Computer Science"),
    ("Computer Science & IT", "Information Technology"),
])
def test_different_names_for_the_same_course_match(typed, funded):
    assert eligible(typed, funded)


def test_similar_but_different_courses_still_do_not_match():
    assert not eligible("Information Systems", "Information Technology")
    assert not eligible("Maths", "Statistics")
