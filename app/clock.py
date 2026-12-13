from datetime import date, datetime, timedelta, timezone
from typing import Optional

# South Africa is always UTC+2 (no daylight saving), so a fixed offset is enough.
SOUTH_AFRICA = timezone(timedelta(hours=2))


def today_sa(now: Optional[datetime] = None) -> date:
    """Today's date in South Africa.

    The hosting server runs on UTC, which is two hours behind. Without this, between
    00:00 and 02:00 in South Africa the app would still think it is yesterday and show
    a bursary that closed today as open. `now` can be passed in for testing.
    """
    now = now or datetime.now(timezone.utc)
    return now.astimezone(SOUTH_AFRICA).date()
