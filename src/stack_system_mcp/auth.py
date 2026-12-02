"""Firebase ID tokens: keep the short-lived token fresh from the refresh token.

The web app signs in with Firebase Auth and keeps the session in IndexedDB.
``session.py`` reads that once; after that the refresh token is enough to mint
new ID tokens without a browser. This module is the only place that talks to
Google's token endpoint.
"""

from __future__ import annotations

import time
from typing import Any

import httpx

SECURETOKEN_URL = "https://securetoken.googleapis.com/v1/token"
# Refresh a little early so a request never travels with a just-expired token.
SKEW_MS = 60_000


class TokenError(RuntimeError):
    """The refresh token was rejected or the endpoint was unavailable."""


def now_ms() -> int:
    return int(time.time() * 1000)


def _expires_at(now: int, expires_in: Any) -> int:
    try:
        seconds = int(expires_in)
    except (TypeError, ValueError) as exc:
        raise TokenError("the token endpoint returned no lifetime") from exc
    return now + seconds * 1000


def refresh(
    blob: dict,
    *,
    transport: httpx.BaseTransport | None = None,
    now: int | None = None,
    timeout: float = 30.0,
) -> dict:
    """Exchange the refresh token for a new ID token and return a new blob."""
    api_key = blob.get("api_key")
    refresh_token = blob.get("refresh_token")
    if not api_key or not refresh_token:
        raise TokenError("the stored session has no refresh token; run login again")

    with httpx.Client(timeout=timeout, transport=transport) as client:
        resp = client.post(
            SECURETOKEN_URL,
            params={"key": api_key},
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            },
        )

    if resp.status_code in (400, 401, 403):
        raise TokenError("the refresh token was rejected; run login again")
    if resp.status_code >= 500:
        raise TokenError(f"the token endpoint returned HTTP {resp.status_code}")
    if resp.status_code >= 400:
        raise TokenError(f"the token endpoint returned HTTP {resp.status_code}")

    try:
        payload = resp.json()
    except ValueError as exc:
        raise TokenError("the token endpoint returned no JSON") from exc

    access_token = payload.get("access_token")
    if not access_token:
        raise TokenError("the token endpoint returned no access token")

    stamp = now if now is not None else now_ms()
    updated = dict(blob)
    updated.update(
        {
            "access_token": access_token,
            "refresh_token": payload.get("refresh_token") or refresh_token,
            "expires_at": _expires_at(stamp, payload.get("expires_in")),
            "refreshed_at": stamp,
            "user_id": payload.get("user_id") or blob.get("uid"),
        }
    )
    return updated


def access_token(
    blob: dict,
    *,
    transport: httpx.BaseTransport | None = None,
    now: int | None = None,
    force: bool = False,
) -> tuple[str, dict]:
    """Return a usable ID token and the (possibly refreshed) blob."""
    stamp = now if now is not None else now_ms()
    token = blob.get("access_token")
    expires_at = int(blob.get("expires_at") or 0)
    if not force and token and expires_at - SKEW_MS > stamp:
        return token, blob
    updated = refresh(blob, transport=transport, now=stamp)
    return updated["access_token"], updated
