import pytest
from app.services.access_tokens import (
    FailureLimiter,
    generate_device_key,
    generate_token,
    hash_token,
    sanitize_device_name,
)


def test_token_is_64_random_bytes_and_hash_is_sha256_hex() -> None:
    token = generate_token()
    assert len(token) >= 86
    assert token != generate_token()
    assert len(hash_token(token)) == 64
    assert hash_token(token) != token
    assert len(generate_device_key()) == 8


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, "Unknown device"),
        ("   ", "Unknown device"),
        ("\x00\x1f\x7f", "Unknown device"),
        ("  Mozilla/5.0\r\n(X11)  ", "Mozilla/5.0(X11)"),
        ("a" * 200, "a" * 64),
    ],
)
def test_device_name_is_sanitized(raw, expected) -> None:
    assert sanitize_device_name(raw) == expected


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
