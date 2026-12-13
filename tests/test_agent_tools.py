import json
from datetime import timedelta

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, Session, create_engine

from app.clock import today_sa
from app.agent.tools import find_matches, get_upcoming_deadlines, list_bursaries, run_tool
from app.models import Bursary

TODAY = today_sa()


def make_bursary(name, deadline, **overrides):
    base = dict(
        name=name, provider="Test", description="Test", fields_of_study="Any",
        min_average=0, provinces="All", eligible_years="All",
        requires_financial_need=False, deadline=deadline, apply_url="https://example.com",
    )
    base.update(overrides)
    return Bursary(**base)


@pytest.fixture
def session():
    """A throwaway in-memory database, so these tests never touch funda.db."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(make_bursary("Closes later", TODAY + timedelta(days=30)))
        db.add(make_bursary("Closes soon", TODAY + timedelta(days=5)))
        db.add(make_bursary("Already closed", TODAY - timedelta(days=5)))
        db.add(make_bursary("No deadline", None))
        db.add(make_bursary("Education only", TODAY + timedelta(days=10), fields_of_study="Education"))
        db.commit()
        yield db


def test_list_bursaries_adds_a_status_to_each_one(session):
    statuses = {b["name"]: b["status"] for b in list_bursaries(session)}
    assert statuses["Closes soon"] == "open"
    assert statuses["Already closed"] == "closed"
    assert statuses["No deadline"] == "no_deadline_recorded"


def test_upcoming_deadlines_are_open_only_and_soonest_first(session):
    result = get_upcoming_deadlines(session)
    names = [b["name"] for b in result["open_now_soonest_first"]]
    assert names == ["Closes soon", "Education only", "Closes later"]
    assert "Already closed" not in names


def test_upcoming_deadlines_do_not_use_a_time_window(session):
    # Regression test for the live-site bug where a bursary was left out by a 30 day window
    days_left = [b["days_left"] for b in get_upcoming_deadlines(session)["open_now_soonest_first"]]
    assert 30 in days_left


def test_no_deadline_bursaries_are_listed_separately_as_unconfirmed(session):
    result = get_upcoming_deadlines(session)
    assert result["status_unknown_no_deadline_recorded"] == ["No deadline"]
    assert "No deadline" not in [b["name"] for b in result["open_now_soonest_first"]]


def test_find_matches_splits_into_two_lists_with_reasons(session):
    result = find_matches(session, field_of_study="Law", province="Gauteng", latest_average=70)
    qualify = {b["name"] for b in result["you_qualify_for"]}
    rejected = {b["name"]: b["why_not"] for b in result["you_do_not_qualify_for"]}

    assert qualify == {"Closes later", "Closes soon", "No deadline"}
    assert "Education only" in rejected and rejected["Education only"]
    assert "Already closed" in rejected


def test_find_matches_reports_the_year_it_used(session):
    result = find_matches(session, field_of_study="Law", province="Gauteng")
    assert result["year_of_study_used"] == 1


def test_run_tool_returns_json_text(session):
    output = run_tool("get_upcoming_deadlines", {}, session)
    assert isinstance(output, str)
    assert "open_now_soonest_first" in json.loads(output)


def test_run_tool_reports_an_unknown_tool_instead_of_crashing(session):
    assert "Unknown tool" in json.loads(run_tool("make_coffee", {}, session))["error"]


def test_run_tool_reports_bad_arguments_instead_of_crashing(session):
    # find_matches needs field_of_study and province
    assert "error" in json.loads(run_tool("find_matches", {}, session))


def test_run_tool_reports_a_blank_field_instead_of_crashing(session):
    output = run_tool("find_matches", {"field_of_study": " ", "province": "Gauteng"}, session)
    assert "error" in json.loads(output)
