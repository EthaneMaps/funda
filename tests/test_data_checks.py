import json
from datetime import date
from pathlib import Path

import pytest

from app.matching import StudentInput, check_bursary, parse_years
from app.models import Bursary

ROOT = Path(__file__).resolve().parent.parent
REAL_DATA = ROOT / "data" / "bursaries.json"
EVAL_DATA = ROOT / "eval" / "eval_bursaries.json"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_parse_years_all_means_no_restriction():
    assert parse_years("All") is None
    assert parse_years("  all ") is None


def test_parse_years_reads_a_list():
    assert parse_years("1") == [1]
    assert parse_years("1, 2") == [1, 2]


@pytest.mark.parametrize("bad", ["first", "1,two", "", "0", "-1", "1,,2"])
def test_parse_years_rejects_garbage(bad):
    with pytest.raises(ValueError):
        parse_years(bad)


def test_garbage_years_no_longer_opens_the_bursary_to_everyone():
    bursary = Bursary(
        id=1, name="Test", provider="Test", description="Test",
        fields_of_study="Any", eligible_years="first", provinces="All",
        deadline=date(2027, 1, 31), apply_url="https://example.com",
    )
    student = StudentInput(field_of_study="Law", province="Gauteng", latest_average=70)
    with pytest.raises(ValueError):
        check_bursary(student, bursary, date(2026, 12, 7))


def test_every_real_bursary_row_is_valid():
    rows = load(REAL_DATA)
    assert rows, "data/bursaries.json is empty"
    for row in rows:
        parse_years(row.get("eligible_years", "All"))
        assert row["apply_url"].startswith("https://"), row["name"]
        assert row["fields_of_study"].strip(), row["name"]
        assert row.get("min_average", 0) >= 0, row["name"]
        if row.get("deadline"):
            date.fromisoformat(row["deadline"])


def test_eval_data_matches_the_real_data():
    """The matching eval must test the same rules the live site uses."""
    real = {row["name"]: row for row in load(REAL_DATA)}
    for row in load(EVAL_DATA):
        assert row["name"] in real, f"{row['name']} is in the eval data but not in the real data"
        assert row == real[row["name"]], f"{row['name']} differs between the two files"
