from datetime import date, datetime, timezone

from app.clock import today_sa


def test_late_evening_utc_is_already_tomorrow_in_south_africa():
    # 23:30 UTC on 30 Dec is 01:30 on 31 Dec in South Africa (UTC+2)
    now = datetime(2026, 12, 30, 23, 30, tzinfo=timezone.utc)
    assert today_sa(now) == date(2026, 12, 31)


def test_midday_is_the_same_day():
    now = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
    assert today_sa(now) == date(2026, 12, 30)


def test_just_before_22_00_utc_is_still_the_same_day():
    now = datetime(2026, 12, 30, 21, 59, tzinfo=timezone.utc)
    assert today_sa(now) == date(2026, 12, 30)


def test_default_uses_the_current_time():
    assert isinstance(today_sa(), date)
