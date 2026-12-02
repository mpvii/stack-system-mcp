"""Signing in: drive a real browser, keep the Firebase session, never the password.

TheStack's web app signs in with Firebase Auth (email/password, Google, Apple or
phone). The honest way to authenticate on someone's behalf is to open a browser
and let them do it there: this process never sees the password or the one-time
code. After sign-in it reads the Firebase user record the app itself stored --
the refresh token, the current ID token and the public web API key -- and puts
them in the Keychain.

From then on ``auth.py`` mints new ID tokens from the refresh token, so tools do
not need a browser.
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime

from . import auth, config, keychain
from .client import NotSignedIn, StackClient

DEFAULT_TIMEOUT = 300.0

_CAPTURE_JS = """
async () => {
  const result = { idb: [], local: [] };
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key && key.startsWith("firebase:authUser:")) {
        result.local.push({ key: key, value: localStorage.getItem(key) });
      }
    }
  } catch (e) {}

  try {
    const dbs = indexedDB.databases ? await indexedDB.databases() : [];
    if (!dbs.some((d) => d && d.name === "firebaseLocalStorageDb")) return result;
    const entries = await new Promise((resolve) => {
      const req = indexedDB.open("firebaseLocalStorageDb");
      req.onerror = () => resolve([]);
      req.onsuccess = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains("firebaseLocalStorage")) {
          resolve([]);
          return;
        }
        const tx = db.transaction("firebaseLocalStorage", "readonly");
        const all = tx.objectStore("firebaseLocalStorage").getAll();
        all.onsuccess = () => resolve(all.result || []);
        all.onerror = () => resolve([]);
      };
    });
    result.idb = entries;
  } catch (e) {}
  return result;
}
"""


class LoginError(RuntimeError):
    """Sign-in could not be started or did not complete."""


class LoginUnavailable(LoginError):
    """Playwright is not installed."""


def _utcnow() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _iso(ms: int | None) -> str | None:
    if not ms:
        return None
    try:
        return datetime.fromtimestamp(ms / 1000, UTC).isoformat(timespec="seconds")
    except (OverflowError, OSError, ValueError):
        return None


def _decode(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return None
    return value


def _blob_from_capture(capture: dict) -> dict | None:
    """Find the Firebase auth user in localStorage or IndexedDB."""
    candidates: list[tuple[str, object]] = []

    for entry in capture.get("idb") or []:
        if not isinstance(entry, dict):
            continue
        key = entry.get("fbase_key") or entry.get("key") or ""
        candidates.append((key, entry.get("value")))

    for entry in capture.get("local") or []:
        if not isinstance(entry, dict):
            continue
        key = entry.get("key") or ""
        candidates.append((key, _decode(entry.get("value"))))

    for key, raw in candidates:
        if not isinstance(key, str) or not key.startswith("firebase:authUser:"):
            continue
        record = _decode(raw)
        if not isinstance(record, dict):
            continue
        manager = record.get("stsTokenManager") or {}
        refresh_token = manager.get("refreshToken")
        access_token = manager.get("accessToken")
        if not refresh_token or not access_token:
            continue
        parts = key.split(":")
        # firebase:authUser:<public web API key>:<app name>
        if len(parts) < 4 or not parts[2]:
            continue
        return {
            "uid": record.get("uid"),
            "email": record.get("email"),
            "display_name": record.get("displayName"),
            "api_key": parts[2],
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_at": manager.get("expirationTime"),
            "saved_at": _utcnow(),
            "project_id": config.PROJECT_ID,
        }
    return None


def current_blob() -> dict:
    blob = keychain.load_blob()
    if not blob:
        raise NotSignedIn("not signed in; run `stack-system-mcp login`")
    return blob


def client() -> StackClient:
    return StackClient(current_blob())


def status() -> dict:
    blob = keychain.load_blob()
    if not blob:
        return {"signed_in": False, "reason": "no session stored"}

    result: dict = {
        "signed_in": False,
        "email": blob.get("email"),
        "uid": blob.get("uid"),
        "saved_at": blob.get("saved_at"),
    }
    try:
        _token, updated = auth.access_token(blob)
    except auth.TokenError as exc:
        result["reason"] = str(exc)
        return result

    if updated != blob:
        keychain.save_blob(updated)
    result.update(
        {
            "signed_in": True,
            "expires_at": _iso(int(updated.get("expires_at") or 0)),
            "refreshed_at": _iso(int(updated.get("refreshed_at") or 0)),
        }
    )
    return result


def logout() -> bool:
    return keychain.delete_blob()


def login(
    *,
    timeout: float = DEFAULT_TIMEOUT,
    force: bool = False,
    headless: bool = False,
) -> dict:
    """Open the web app, wait for the user to sign in, store the session."""
    if not force:
        blob = keychain.load_blob()
        if blob:
            try:
                auth.access_token(blob)
            except auth.TokenError:
                pass
            else:
                return {"already_signed_in": True, **status()}

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise LoginUnavailable(
            "login needs Playwright: pip install 'stack-system-mcp[login]' "
            "&& playwright install chromium"
        ) from exc

    blob: dict | None = None
    closed_early = False

    with sync_playwright() as pw:
        from playwright.sync_api import Error as PlaywrightError

        browser = pw.chromium.launch(headless=headless)
        context = browser.new_context()
        page = context.new_page()
        try:
            page.goto(config.APP_URL + config.SIGNIN_PATH, wait_until="domcontentloaded")
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                if page.is_closed():
                    closed_early = True
                    break
                try:
                    capture = page.evaluate(_CAPTURE_JS)
                    blob = _blob_from_capture(capture)
                    if blob is not None:
                        break
                    page.wait_for_timeout(1000)
                except PlaywrightError:
                    # Navigation, a popup closing, or the user closing the window.
                    if page.is_closed():
                        closed_early = True
                        break
                    page.wait_for_timeout(500)
        finally:
            context.close()
            browser.close()

    if blob is None:
        if closed_early:
            raise LoginError(
                "the browser window was closed before sign-in finished; run login again "
                "and leave the window open until it closes itself"
            )
        raise LoginError(
            f"no Firebase session after {int(timeout)}s; "
            "make sure the browser reached the dashboard while signed in"
        )

    keychain.save_blob(blob)
    return {
        "signed_in": True,
        "email": blob.get("email"),
        "uid": blob.get("uid"),
        "saved_at": blob.get("saved_at"),
        "expires_at": _iso(int(blob.get("expires_at") or 0)),
    }
