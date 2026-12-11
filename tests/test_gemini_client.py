from __future__ import annotations

import pytest

from indicquest.translation.gemini_client import GeminiClient, RateLimiter


def test_gemini_client_init_sets_rate_limiter() -> None:
    client = GeminiClient(
        api_key="dummy-key",
        model="gemini-2.5-flash",
        requests_per_minute=15,
        max_retries=3,
        initial_backoff_seconds=1.5,
    )
    assert client.rate_limiter.requests_per_minute == 15
    assert client.max_retries == 3


def test_gemini_client_stubs_raise_not_implemented() -> None:
    limiter = RateLimiter(requests_per_minute=15)
    client = GeminiClient(api_key="dummy-key", model="gemini-2.5-flash", requests_per_minute=15)
    with pytest.raises(NotImplementedError):
        limiter.acquire()
    with pytest.raises(NotImplementedError):
        client.generate_json("Translate this")
