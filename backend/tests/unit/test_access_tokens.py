from unittest.mock import Mock

import pytest
from app.auth import session
from app.services.access_tokens import (
    FailureLimiter,
    generate_device_key,
    generate_token,
    hash_token,
)


@pytest.mark.parametrize("token", [None, "", "too-short", "+" + "A" * 85, "A" * 85 + "B", "A" * 86 + "=="])
def test_identify_skips_database_for_missing_or_malformed_token(monkeypatch, token) -> None:
    connect = Mock()
    monkeypatch.setattr(session, "connect", connect)
    assert session.identify(token) is None
    connect.assert_not_called()


def test_identify_checks_a_well_formed_token_in_database(monkeypatch) -> None:
    token = generate_token()
    connect = Mock()
    verify = Mock(return_value=None)
    monkeypatch.setattr(session, "connect", connect)
    monkeypatch.setattr(session, "verify_access_token", verify)
    assert session.identify(token) is None
    verify.assert_called_once_with(connect.return_value, token)
    connect.return_value.close.assert_called_once()


def test_token_is_64_random_bytes_and_hash_is_sha256_hex() -> None:
    token = generate_token()
    assert len(token) >= 86
    assert token != generate_token()
    assert len(hash_token(token)) == 64
    assert hash_token(token) != token
    assert len(generate_device_key()) == 8


def test_limiter_counts_pending_and_failed_attempts_per_client(monkeypatch) -> None:
    clock = [1000.0]
    monkeypatch.setattr("app.services.access_tokens.time.monotonic", lambda: clock[0])
    limiter = FailureLimiter(max_failures=2, window_seconds=10)
    with limiter.reserve("a") as first, limiter.reserve("a") as second:
        assert not isinstance(first, int)
        assert not isinstance(second, int)
        with limiter.reserve("a") as blocked, limiter.reserve("b") as other:
            assert isinstance(blocked, int) and blocked >= 1
            assert not isinstance(other, int)
        first.failed = True
    with limiter.reserve("a") as replacement:
        assert not isinstance(replacement, int)
        replacement.failed = True
    with limiter.reserve("a") as blocked:
        assert isinstance(blocked, int) and blocked >= 1
    clock[0] += 11
    with limiter.reserve("a") as available:
        assert not isinstance(available, int)


def test_limiter_evicts_only_inactive_clients_at_capacity(monkeypatch) -> None:
    clock = [1000.0]
    monkeypatch.setattr("app.services.access_tokens.time.monotonic", lambda: clock[0])
    limiter = FailureLimiter(max_failures=1, window_seconds=10, max_clients=2)
    with limiter.reserve("a") as active:
        assert not isinstance(active, int)
        clock[0] += 11
        with limiter.reserve("b") as old:
            assert not isinstance(old, int)
            old.failed = True
        with limiter.reserve("c") as replacement:
            assert not isinstance(replacement, int)
            with limiter.reserve("a") as same, limiter.reserve("d") as new:
                assert isinstance(same, int) and same >= 1
                assert isinstance(new, int) and new >= 1
        with limiter.reserve("b") as evicted:
            assert not isinstance(evicted, int)


def test_limiter_reset_clears_failures_but_keeps_reservations() -> None:
    limiter = FailureLimiter(max_failures=2)
    with limiter.reserve("a") as failed:
        assert not isinstance(failed, int)
        failed.failed = True
    with limiter.reserve("a") as active:
        assert not isinstance(active, int)
        limiter.reset("a")
        with limiter.reserve("a") as available:
            assert not isinstance(available, int)
            with limiter.reserve("a") as blocked:
                assert isinstance(blocked, int) and blocked >= 1
