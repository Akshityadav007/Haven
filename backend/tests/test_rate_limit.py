from app.rate_limit import FailedLoginLimiter


def test_failed_login_limiter_enforces_window_and_expires_attempts():
    limiter = FailedLoginLimiter(max_attempts=3, window_seconds=60, max_clients=2)
    for now in (0.0, 1.0, 2.0):
        assert not limiter.is_limited("127.0.0.1", now)
        limiter.record_failure("127.0.0.1", now)
    assert limiter.is_limited("127.0.0.1", 3.0)
    assert not limiter.is_limited("127.0.0.1", 63.0)


def test_failed_login_limiter_bounds_distinct_clients():
    limiter = FailedLoginLimiter(max_attempts=3, window_seconds=60, max_clients=1)
    assert not limiter.is_limited("one", 0.0)
    limiter.record_failure("one", 0.0)
    assert limiter.is_limited("two", 1.0)
