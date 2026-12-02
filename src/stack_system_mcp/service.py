"""One function per tool, plus the discovery pass used while tuning shapes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import config, parse, session
from .client import NotSignedIn, StackClient


def _context(client: StackClient) -> dict[str, Any]:
    """The account's active golfer.

    One account can hold several golfers ("Stable of Golfers"). The web app
    keeps the active one on ``users/{uid}.activeProfileId`` and that golfer's
    data on ``profiles/{id}``; the primary golfer's id is the uid itself.
    """
    uid = client.blob.get("uid")
    if not uid:
        raise NotSignedIn("the stored session has no uid; run login again")
    user = client.document(f"users/{uid}") or {}
    active_id = user.get("activeProfileId") or uid
    profile = client.document(f"profiles/{active_id}") or {}
    return {"uid": uid, "user": user, "active_id": active_id, "profile": profile}


def _with_context(fn):
    with session.client() as client:
        return fn(client, _context(client))


def profile() -> dict:
    def run(client: StackClient, context: dict) -> dict:
        return parse.profile(client.blob, context["user"], context["profile"], context["active_id"])

    return _with_context(run)


def access() -> dict:
    with session.client() as client:
        context = _context(client)
        verify = client.call("ts2_verifyAccess")
        return parse.access(verify, context["user"])


def home() -> dict:
    return _with_context(
        lambda client, context: parse.home(
            client.call(
                "ts2_getHomeMetrics",
                {"locale": config.LOCALE, "profileId": context["active_id"]},
            )
        )
    )


def program() -> dict:
    def run(client: StackClient, context: dict) -> dict:
        active = context["active_id"]
        raw = client.call(
            "ts2_calcProgramStats",
            {"locale": config.LOCALE, "profileId": active, "programId": active},
        )
        return parse.program(raw)

    return _with_context(run)


def lifetime() -> dict:
    return _with_context(
        lambda client, context: parse.lifetime(
            client.call("ts2_calcLifetimeShareStats", {"profileId": context["active_id"]})
        )
    )


def baseline() -> dict:
    return _with_context(
        lambda client, context: parse.baseline(
            client.call(
                "ts2_calcBaselineShareStats",
                {"locale": config.LOCALE, "profileId": context["active_id"]},
            )
        )
    )


def last_session() -> dict:
    return _with_context(lambda client, context: parse.last_session(context["profile"]))


def checkpoint() -> dict:
    return _with_context(
        lambda client, context: parse.checkpoint(
            client.call(
                "ts2_getCheckpoint",
                {
                    "locale": config.LOCALE,
                    "profileId": context["active_id"],
                    "prevId": None,
                    "prevFinished": None,
                    "prevGritWindow": None,
                    "recent": True,
                },
            )
        )
    )


def templates() -> dict:
    def run(client: StackClient, context: dict) -> dict:
        raw = client.call(
            "ts2_getTemplates",
            {"locale": config.LOCALE, "profileId": context["active_id"]},
        )
        result = parse.templates(raw)
        active = (context["profile"].get("activeProgram") or {}).get("name")
        for item in result["programs"]:
            item["active"] = bool(active) and item.get("name") == active
        return result

    return _with_context(run)


def rounds() -> dict:
    return _with_context(
        lambda client, context: parse.rounds(
            client.call(
                "ts2_getStatsHomeStats",
                {"locale": config.LOCALE, "profileId": context["active_id"]},
            )
        )
    )


# --------------------------------------------------------------------------- #
# Development-only discovery
# --------------------------------------------------------------------------- #
def discover(out: str | Path = "samples/discover") -> dict[str, Any]:
    """Call the app's read functions and save raw JSON for parser work.

    Raw account data is personal: the output directory is git-ignored and must
    stay that way. The next-session callable is never included because it
    materialises a session.
    """
    target = Path(out)
    target.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {"functions": {}, "documents": {}}

    with session.client() as client:
        context = _context(client)
        active = context["active_id"]
        report["profile_id"] = active

        calls: list[tuple[str, dict]] = [
            ("ts2_verifyAccess", {}),
            ("ts2_getHomeMetrics", {"locale": config.LOCALE, "profileId": active}),
            ("ts2_getStatsHomeStats", {"locale": config.LOCALE, "profileId": active}),
            (
                "ts2_calcProgramStats",
                {"locale": config.LOCALE, "profileId": active, "programId": active},
            ),
            ("ts2_calcLifetimeShareStats", {"profileId": active}),
            ("ts2_calcBaselineShareStats", {"locale": config.LOCALE, "profileId": active}),
            (
                "ts2_getCheckpoint",
                {
                    "locale": config.LOCALE,
                    "profileId": active,
                    "prevId": None,
                    "prevFinished": None,
                    "prevGritWindow": None,
                    "recent": True,
                },
            ),
            ("ts2_getTemplates", {"locale": config.LOCALE, "profileId": active}),
        ]

        for name, data in calls:
            try:
                result = client.call(name, data)
            except Exception as exc:  # noqa: BLE001 - discovery reports, never raises
                report["functions"][name] = {"error": str(exc)}
                continue
            path = target / f"{name}.json"
            path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
            report["functions"][name] = {
                "saved": str(path),
                "type": type(result).__name__,
                "bytes": path.stat().st_size,
            }

        documents = {
            "users": f"users/{context['uid']}",
            "profile": f"profiles/{active}",
        }
        for label, path in documents.items():
            try:
                result = client.document(path)
            except Exception as exc:  # noqa: BLE001
                report["documents"][label] = {"error": str(exc)}
                continue
            if result is None:
                report["documents"][label] = {"missing": True}
                continue
            saved = target / f"{label}.json"
            saved.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
            report["documents"][label] = {"saved": str(saved), "bytes": saved.stat().st_size}

    return report
