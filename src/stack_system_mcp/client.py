"""HTTP access to TheStack's Firebase backend.

Two surfaces are used:

* **Callable Cloud Functions** (``ts2_*``) for the app's own views — home
  metrics, programme stats, checkpoints, templates. They take ``{"data": ...}``
  and a Firebase ID token as a bearer credential.
* **Firestore document reads** for the signed-in user's membership and profile
  records, which the web app also reads directly.

Both answer ``401`` when the token is stale or the refresh token is dead, which
is the signal to run login again. The client refreshes once, transparently, and
persists the new token through ``persist``.

Nothing here writes: the callables used are reads, and Firestore access is
GET-only. The app's next-session callable is deliberately absent because it
materialises a session; see ``AGENTS.md``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx

from . import auth, config, keychain
from .parse import decode_fields

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/127.0 Safari/537.36"
)


class NotSignedIn(RuntimeError):
    """No usable Firebase session: run login again."""


class StackError(RuntimeError):
    """The backend answered with an error or an unexpected shape."""


Persist = Callable[[dict], None]

# The read-only boundary. A callable that is not on this list cannot be reached
# from this package, even if someone adds a service function by mistake. The
# next-session callable is deliberately absent: it materialises a session.
ALLOWED_CALLS = frozenset(
    {
        "ts2_verifyAccess",
        "ts2_getHomeMetrics",
        "ts2_getStatsHomeStats",
        "ts2_calcProgramStats",
        "ts2_calcLifetimeShareStats",
        "ts2_calcBaselineShareStats",
        "ts2_getCheckpoint",
        "ts2_getTemplates",
    }
)


def _default_persist(blob: dict) -> None:
    keychain.save_blob(blob)


class StackClient:
    def __init__(
        self,
        blob: dict,
        *,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
        persist: Persist | None = None,
    ) -> None:
        self.blob = dict(blob)
        self._persist = persist or _default_persist
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=timeout,
            transport=transport,
            follow_redirects=True,
        )

    def __enter__(self) -> StackClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def _token(self, *, force: bool = False) -> str:
        try:
            token, updated = auth.access_token(self.blob, force=force)
        except auth.TokenError as exc:
            raise NotSignedIn(str(exc)) from exc
        if updated != self.blob:
            self.blob = updated
            self._persist(updated)
        return token

    def _authorization(self, *, force: bool = False) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._token(force=force)}"}

    def call(self, name: str, data: dict | None = None) -> Any:
        """Call one Firebase callable function and return its ``result``."""
        if name not in ALLOWED_CALLS:
            raise StackError(f"refusing to call {name!r}: it is not a read-only tool")

        last: httpx.Response | None = None
        for attempt in (0, 1):
            resp = self._client.post(
                f"{config.FUNCTIONS_BASE}/{name}",
                json={"data": data or {}},
                headers=self._authorization(force=attempt == 1),
            )
            last = resp
            if resp.status_code in (401, 403):
                continue
            break

        assert last is not None
        if last.status_code in (401, 403):
            raise NotSignedIn("the Firebase session was rejected; run login again")
        if last.status_code >= 500:
            raise StackError(f"{name} returned HTTP {last.status_code}")
        if last.status_code >= 400:
            raise StackError(f"{name} returned HTTP {last.status_code}: {_snippet(last)}")

        payload = _json(last, name)
        if isinstance(payload, dict) and payload.get("error"):
            error = payload["error"]
            message = error.get("message") if isinstance(error, dict) else str(error)
            raise StackError(message or f"{name} returned an error")
        if not isinstance(payload, dict) or "result" not in payload:
            raise StackError(f"{name} returned an unexpected shape")
        return payload["result"]

    def document(self, path: str) -> dict | None:
        """Read one Firestore document and decode its fields.

        Returns ``None`` for a missing document. A permission error is reported
        as ``StackError`` rather than being mistaken for an expired session.
        """
        url = f"{config.FIRESTORE_BASE}/{path.strip('/')}"
        resp = self._client.get(url, headers=self._authorization())
        if resp.status_code == 401:
            resp = self._client.get(url, headers=self._authorization(force=True))
        if resp.status_code == 401:
            raise NotSignedIn("the database rejected the session; run login again")
        if resp.status_code == 404:
            return None
        if resp.status_code == 403:
            raise StackError(f"no permission to read {path}")
        if resp.status_code >= 400:
            raise StackError(f"reading {path} returned HTTP {resp.status_code}: {_snippet(resp)}")

        payload = _json(resp, path)
        if not isinstance(payload, dict) or "fields" not in payload:
            raise StackError(f"{path} returned an unexpected shape")
        data = decode_fields(payload.get("fields") or {})
        data["_id"] = str(payload.get("name") or path).rsplit("/", 1)[-1]
        return data


def _json(resp: httpx.Response, what: str) -> Any:
    try:
        return resp.json()
    except ValueError as exc:
        raise StackError(f"{what} returned no JSON") from exc


def _snippet(resp: httpx.Response) -> str:
    return (resp.text or "")[:200].replace("\n", " ")
