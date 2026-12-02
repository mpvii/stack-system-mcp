from __future__ import annotations

import httpx
import pytest

from stack_system_mcp import auth


def _blob(**overrides):
    value = {
        "uid": "uid-1",
        "api_key": "test-public-key",
        "access_token": "old-access",
        "refresh_token": "old-refresh",
        "expires_at": 0,
    }
    value.update(overrides)
    return value


def test_refresh_rotates_tokens_and_sets_expiry() -> None:
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = request.read().decode()
        return httpx.Response(
            200,
            json={
                "access_token": "new-access",
                "refresh_token": "new-refresh",
                "expires_in": "3600",
                "user_id": "uid-1",
            },
        )

    updated = auth.refresh(
        _blob(), transport=httpx.MockTransport(handler), now=1_000_000
    )

    assert updated["access_token"] == "new-access"
    assert updated["refresh_token"] == "new-refresh"
    assert updated["expires_at"] == 1_000_000 + 3_600_000
    assert "key=test-public-key" in seen["url"]
    assert "grant_type=refresh_token" in seen["body"]


def test_refresh_rejection_is_a_token_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": {"message": "INVALID_REFRESH_TOKEN"}})

    with pytest.raises(auth.TokenError):
        auth.refresh(_blob(), transport=httpx.MockTransport(handler), now=1_000_000)


def test_access_token_is_reused_while_fresh() -> None:
    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover - must not run
        raise AssertionError("a fresh token must not be refreshed")

    token, blob = auth.access_token(
        _blob(access_token="fresh", expires_at=2_000_000),
        transport=httpx.MockTransport(handler),
        now=1_000_000,
    )
    assert token == "fresh"
    assert blob["access_token"] == "fresh"


def test_access_token_refreshes_when_expired() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"access_token": "new", "refresh_token": "r2", "expires_in": "3600"},
        )

    token, blob = auth.access_token(
        _blob(expires_at=1_000_000), transport=httpx.MockTransport(handler), now=1_000_000
    )
    assert token == "new"
    assert blob["refresh_token"] == "r2"


def test_refresh_requires_stored_credentials() -> None:
    with pytest.raises(auth.TokenError):
        auth.refresh(_blob(api_key=""))
    with pytest.raises(auth.TokenError):
        auth.refresh(_blob(refresh_token=""))
