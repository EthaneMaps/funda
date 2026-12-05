from app.ratelimit import DAY_MESSAGE, MINUTE_MESSAGE, RateLimiter


def test_blocks_after_the_per_minute_limit():
    limiter = RateLimiter(per_minute=2, per_day=100)
    assert limiter.check("a", now=0) is None
    assert limiter.check("a", now=1) is None
    assert limiter.check("a", now=2) == MINUTE_MESSAGE


def test_different_visitors_are_counted_separately():
    limiter = RateLimiter(per_minute=1, per_day=100)
    assert limiter.check("a", now=0) is None
    assert limiter.check("b", now=0) is None
    assert limiter.check("a", now=1) == MINUTE_MESSAGE


def test_allowed_again_after_the_minute_passes():
    limiter = RateLimiter(per_minute=1, per_day=100)
    assert limiter.check("a", now=0) is None
    assert limiter.check("a", now=30) == MINUTE_MESSAGE
    assert limiter.check("a", now=61) is None


def test_daily_cap_blocks_everyone():
    limiter = RateLimiter(per_minute=10, per_day=2)
    assert limiter.check("a", now=0) is None
    assert limiter.check("b", now=1) is None
    assert limiter.check("c", now=2) == DAY_MESSAGE


def test_blocked_requests_do_not_use_up_the_daily_cap():
    limiter = RateLimiter(per_minute=1, per_day=2)
    assert limiter.check("a", now=0) is None
    assert limiter.check("a", now=1) == MINUTE_MESSAGE  # blocked, should not be counted
    assert limiter.check("b", now=2) is None            # still within the daily cap of 2
    assert limiter.check("c", now=3) == DAY_MESSAGE