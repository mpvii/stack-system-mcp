from __future__ import annotations

import httpx
import pytest

from stack_system_mcp import auth
from stack_system_mcp.client import NotSignedIn, StackClient, StackError

from . import fixtures


def _client(handler, persist=None) -> StackClient:
    return StackClient(
        fixtures.BLOB,
        transport=httpx.MockTransport(handler),
        persist=persist or (lambda blob: None),
    )


def test_call_returns_the_result() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/ts2_verifyAccess")
        assert request.headers["authorization"] == "Bearer test-access-token"
        assert request.read() == b'{"data":{}}'
        return httpx.Response(200, json={"result": {"hasSpeedAccess": True}})

    assert _client(handler).call("ts2_verifyAccess") == {"hasSpeedAccess": True}


def test_call_surfaces_a_firebase_error_message() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"error": {"message": "not found"}})

    with pytest.raises(StackError, match="not found"):
        _client(handler).call("ts2_verifyAccess")


def test_call_refreshes_once_after_401(monkeypatch) -> None:
    seen: list[str] = []

    def fake_refresh(blob, **kwargs):
        updated = dict(blob)
        updated.update({"access_token": "fresh", "expires_at": 9_999_999_999_999})
        return updated

    monkeypatch.setattr(auth, "refresh", fake_refresh)
    persisted: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["authorization"])
        if len(seen) == 1:
            return httpx.Response(401)
        return httpx.Response(200, json={"result": {"ok": True}})

    client = _client(handler, persist=lambda blob: persisted.append(blob["access_token"]))
    assert client.call("ts2_verifyAccess") == {"ok": True}
    assert seen == ["Bearer test-access-token", "Bearer fresh"]
    assert persisted == ["fresh"]


def test_call_reports_a_dead_session_after_two_401s(monkeypatch) -> None:
    def fake_refresh(blob, **kwargs):
        return dict(blob)

    monkeypatch.setattr(auth, "refresh", fake_refresh)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401)

    with pytest.raises(NotSignedIn):
        _client(handler).call("ts2_verifyAccess")


def test_call_rejects_unknown_functions() -> None:
    with pytest.raises(StackError):
        _client(lambda request: httpx.Response(500)).call("deleteEverything")


def test_document_decodes_fields_and_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/users/uid-1")
        return httpx.Response(
            200,
            json={
                "name": "projects/p/databases/(default)/documents/users/uid-1",
                "fields": {
                    "email": {"stringValue": "alex@example.invalid"},
                    "count": {"integerValue": "3"},
                },
            },
        )

    result = _client(handler).document("users/uid-1")
    assert result == {"email": "alex@example.invalid", "count": 3, "_id": "uid-1"}


def test_document_missing_is_none_and_denied_is_an_error() -> None:
    assert _client(lambda request: httpx.Response(404)).document("profiles/x") is None
    with pytest.raises(StackError, match="permission"):
        _client(lambda request: httpx.Response(403)).document("profiles/x")
