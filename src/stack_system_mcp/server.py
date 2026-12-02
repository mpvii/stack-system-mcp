"""MCP server and CLI.

Tools are read-only except ``stack_login``/``stack_logout``, which touch only
this machine's Keychain item. Signing in never sends a password from this
process: the browser window takes it.

The app's next-session callable is not exposed: it materialises a session. See
``AGENTS.md``.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from typing import Any

from mcp.server import MCPServer

from . import service, session
from .client import NotSignedIn, StackError
from .session import LoginError, LoginUnavailable

mcp = MCPServer(
    "stack",
    instructions=(
        "Read-only access to the signed-in user's TheStack System speed-training "
        "account. Call stack_status first. If it reports signed_in=false, tell the "
        "user to run `stack-system-mcp login` (or call stack_login) before asking "
        "for data. stack_profile identifies the active golfer, stack_access gives "
        "entitlements, stack_home the training home, stack_program the active "
        "programme's aggregate stats, stack_last_session the latest set-by-set "
        "peaks, stack_lifetime the all-time speed gains, stack_baseline the "
        "baseline test, stack_checkpoint the recent checkpoint, stack_templates "
        "the programme catalogue, and stack_rounds the golf rounds/strokes-gained "
        "stats. Nothing writes to TheStack."
    ),
)


def _guarded(fn, *args, **kwargs) -> dict[str, Any]:
    try:
        return fn(*args, **kwargs)
    except NotSignedIn as exc:
        return {"error": str(exc), "hint": "run `stack-system-mcp login` and try again"}
    except StackError as exc:
        return {"error": str(exc)}


@mcp.tool()
def stack_status() -> dict[str, Any]:
    """Whether the machine holds a live TheStack session."""
    try:
        return session.status()
    except Exception as exc:  # noqa: BLE001 - status must never crash a client
        return {"signed_in": False, "error": str(exc)}


@mcp.tool()
def stack_login(force: bool = False, timeout_seconds: int = 300) -> dict[str, Any]:
    """Open a browser for the user to sign in; store only the Firebase session.

    The user signs in with email, Google, Apple or phone in the window. Requires
    the optional ``login`` extra and a desktop session.
    """
    try:
        return session.login(timeout=float(timeout_seconds), force=force)
    except (LoginUnavailable, LoginError) as exc:
        return {"error": str(exc)}


@mcp.tool()
def stack_logout() -> dict[str, Any]:
    """Remove the stored session from the Keychain."""
    try:
        return {"removed": session.logout()}
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}


@mcp.tool()
def stack_profile() -> dict[str, Any]:
    """The account and the active golfer: name, handicap, driver, membership."""
    return _guarded(service.profile)


@mcp.tool()
def stack_access() -> dict[str, Any]:
    """Entitlements and membership dates for the account."""
    return _guarded(service.access)


@mcp.tool()
def stack_home() -> dict[str, Any]:
    """The training home: programme label, speed card and golf headline."""
    return _guarded(service.home)


@mcp.tool()
def stack_program() -> dict[str, Any]:
    """The active programme: speeds, distance potential, grit and sessions done."""
    return _guarded(service.program)


@mcp.tool()
def stack_lifetime() -> dict[str, Any]:
    """All-time speed training: speed gained, peak eSpeed, swings and sessions."""
    return _guarded(service.lifetime)


@mcp.tool()
def stack_baseline() -> dict[str, Any]:
    """The baseline test: driver eSpeed, distance potential, recommendation."""
    return _guarded(service.baseline)


@mcp.tool()
def stack_last_session() -> dict[str, Any]:
    """The latest completed session's set-by-set peak speeds."""
    return _guarded(service.last_session)


@mcp.tool()
def stack_checkpoint() -> dict[str, Any]:
    """The current or most recent progress checkpoint and its grit window."""
    return _guarded(service.checkpoint)


@mcp.tool()
def stack_templates() -> dict[str, Any]:
    """The programme catalogue: name, group, session count and phases."""
    return _guarded(service.templates)


@mcp.tool()
def stack_rounds() -> dict[str, Any]:
    """Stack Stats: rounds, strokes gained, driving and putting over the last five."""
    return _guarded(service.rounds)


def _print(value: Any) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


def main(argv: list[str] | None = None) -> None:
    # httpx logs every request URL at INFO; the database token travels in a
    # query parameter, so that log line would print a bearer credential.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

    parser = argparse.ArgumentParser(prog="stack-system-mcp")
    sub = parser.add_subparsers(dest="command")

    p_login = sub.add_parser("login", help="sign in through a browser window")
    p_login.add_argument("--timeout", type=int, default=int(session.DEFAULT_TIMEOUT))
    p_login.add_argument("--force", action="store_true", help="sign in even if a session works")
    p_login.add_argument("--headless", action="store_true")

    sub.add_parser("status", help="show whether a live session is stored")
    sub.add_parser("logout", help="remove the stored session")

    p_discover = sub.add_parser(
        "discover", help="call the app's read functions and save raw JSON for parser work"
    )
    p_discover.add_argument("--out", default="samples/discover")

    sub.add_parser("serve", help="run the MCP server on stdio (default)")

    args = parser.parse_args(argv)

    if args.command in (None, "serve"):
        mcp.run(transport="stdio")
        return

    if args.command == "login":
        try:
            _print(
                session.login(
                    timeout=float(args.timeout), force=args.force, headless=args.headless
                )
            )
        except (LoginUnavailable, LoginError) as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(1) from exc
        return

    if args.command == "status":
        _print(session.status())
        return

    if args.command == "logout":
        _print({"removed": session.logout()})
        return

    if args.command == "discover":
        _print(service.discover(args.out))
        return


if __name__ == "__main__":  # pragma: no cover
    main()
