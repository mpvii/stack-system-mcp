"""macOS Keychain storage for the Firebase session.

The stored blob holds the refresh token, the current ID token, the public
Firebase web API key, and the browser cookies from the sign-in. It is a bearer
credential: treat the Keychain item like a password, and never print it.

Only the macOS ``security`` binary is used; there is no third-party keyring
dependency.
"""

from __future__ import annotations

import json
import os
import subprocess

from . import config

SERVICE = config.KEYCHAIN_SERVICE
ACCOUNT = config.KEYCHAIN_ACCOUNT


class KeychainError(RuntimeError):
    """The Keychain could not be read or written."""


def supported() -> bool:
    return os.uname().sysname == "Darwin"


def _run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["security", *args],
        capture_output=True,
        text=True,
        check=False,
    )


def load_blob(account: str = ACCOUNT) -> dict | None:
    """Return the stored session dict for ``account``, or ``None``."""
    if not supported():
        raise KeychainError("the Keychain is only available on macOS")
    proc = _run(["find-generic-password", "-s", SERVICE, "-a", account, "-w"])
    if proc.returncode != 0:
        # -w exits 44 (errSecItemNotFound) when the item is absent.
        return None
    raw = proc.stdout.strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def save_blob(blob: dict, account: str = ACCOUNT) -> None:
    if not supported():
        raise KeychainError("the Keychain is only available on macOS")
    proc = _run(
        [
            "add-generic-password",
            "-U",
            "-s",
            SERVICE,
            "-a",
            account,
            "-l",
            f"TheStack session ({account})",
            "-w",
            json.dumps(blob, separators=(",", ":")),
        ]
    )
    if proc.returncode != 0:
        raise KeychainError(proc.stderr.strip() or "could not write to the Keychain")


def delete_blob(account: str = ACCOUNT) -> bool:
    """Delete the stored session. Returns ``True`` if an item was removed."""
    if not supported():
        raise KeychainError("the Keychain is only available on macOS")
    proc = _run(["delete-generic-password", "-s", SERVICE, "-a", account])
    return proc.returncode == 0
