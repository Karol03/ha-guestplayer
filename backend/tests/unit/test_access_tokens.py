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


def test_limiter_blocks_per_client_and_expires(monkeypatch) -> None:
    clock = [1000.0]
    monkeypatch.setattr("app.services.access_tokens.time.monotonic", lambda: clock[0])
    limiter = FailureLimiter(max_failures=2, window_seconds=10)
    assert limiter.retry_after("a") is None
    limiter.record_failure("a")
    limiter.record_failure("a")
    assert limiter.retry_after("a") >= 1
    assert limiter.retry_after("b") is None
    clock[0] += 11
    assert limiter.retry_after("a") is None
    limiter.record_failure("a")
    limiter.record_failure("a")
    limiter.reset("a")
    assert limiter.retry_after("a") is None


def test_limiter_memory_is_bounded() -> None:
    limiter = FailureLimiter(max_failures=1, window_seconds=300, max_clients=3)
    for client in ("a", "b", "c", "d", "e"):
        limiter.record_failure(client)
    assert len(limiter._failures) == 3
    assert limiter.retry_after("e") is not None
    assert limiter.retry_after("a") is None
