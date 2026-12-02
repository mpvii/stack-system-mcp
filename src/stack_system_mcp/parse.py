"""Pure functions that turn TheStack payloads into small, stable dictionaries.

The backend returns Firestore documents (typed field maps), callable results
(plain JSON with occasional ``{_seconds, _nanoseconds}`` timestamps) and the
web app's home cards. Nothing here touches the network, so every shape is
testable against invented fixtures.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any


# --------------------------------------------------------------------------- #
# Firestore values
# --------------------------------------------------------------------------- #
def decode_value(value: Any) -> Any:
    """Decode one Firestore ``Value`` into plain Python."""
    if not isinstance(value, dict) or not value:
        return None
    if "stringValue" in value:
        return value["stringValue"]
    if "integerValue" in value:
        try:
            return int(value["integerValue"])
        except (TypeError, ValueError):
            return None
    if "doubleValue" in value:
        try:
            return float(value["doubleValue"])
        except (TypeError, ValueError):
            return None
    if "booleanValue" in value:
        return bool(value["booleanValue"])
    if "timestampValue" in value:
        return value["timestampValue"]
    if "nullValue" in value:
        return None
    if "mapValue" in value:
        return decode_fields((value["mapValue"] or {}).get("fields") or {})
    if "arrayValue" in value:
        return [decode_value(item) for item in (value["arrayValue"] or {}).get("values") or []]
    if "referenceValue" in value:
        return value["referenceValue"]
    if "geoPointValue" in value:
        point = value["geoPointValue"] or {}
        return {"latitude": point.get("latitude"), "longitude": point.get("longitude")}
    return None


def decode_fields(fields: dict) -> dict:
    return {name: decode_value(value) for name, value in (fields or {}).items()}


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def timestamp(value: Any) -> str | None:
    """An ISO-8601 UTC timestamp from a callable timestamp or an ISO string."""
    if isinstance(value, str) and value:
        return value
    if isinstance(value, dict) and "_seconds" in value:
        try:
            seconds = int(value["_seconds"])
        except (TypeError, ValueError):
            return None
        return datetime.fromtimestamp(seconds, UTC).isoformat(timespec="seconds")
    return None


def epoch_ms(value: Any) -> str | None:
    """An ISO-8601 UTC timestamp from milliseconds since the epoch."""
    if not isinstance(value, (int, float)):
        return None
    try:
        return datetime.fromtimestamp(value / 1000, UTC).isoformat(timespec="seconds")
    except (OverflowError, OSError, ValueError):
        return None


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _rounded(value: Any, digits: int = 1) -> float | None:
    number = _number(value)
    return round(number, digits) if number is not None else None


def _integer(value: Any) -> int | None:
    number = _number(value)
    return int(number) if number is not None else None


def _first_int(text: str | None) -> int | None:
    if not text:
        return None
    digits = "".join(ch if ch.isdigit() else " " for ch in text).split()
    return int(digits[0]) if digits else None


# --------------------------------------------------------------------------- #
# Callable results
# --------------------------------------------------------------------------- #
def home(raw: dict | None) -> dict:
    """The home screen: programme label plus the speed and golf headline cards."""
    raw = raw or {}
    cards = raw.get("cards") or {}

    def metrics_of(card: dict) -> dict[str, Any]:
        found: dict[str, Any] = {}
        for metric in card.get("metrics") or []:
            label = metric.get("label")
            if label:
                found[label] = metric.get("raw", metric.get("value"))
        return found

    speed_card = cards.get("speed") or {}
    golf_card = cards.get("stats") or {}
    speed_metrics = metrics_of(speed_card)
    golf_metrics = metrics_of(golf_card)

    to_par = next((v for k, v in golf_metrics.items() if k.startswith("To par")), None)
    best_category = next(
        (k.split(": ", 1)[1] for k in golf_metrics if k.startswith("Best SG category: ")),
        None,
    )

    other: dict[str, Any] = {}
    for name in ("wedging", "putting", "practice"):
        card = cards.get(name)
        if not card:
            continue
        other[name] = {
            "metrics": metrics_of(card),
            "message": card.get("message"),
            "headline": card.get("headline"),
        }

    return {
        "program": (raw.get("header") or {}).get("programLabel"),
        "speed": {
            "stack_speed_mph": _rounded(speed_metrics.get("Stack Speed")),
            "grit_score": _rounded(speed_metrics.get("Grit score")),
            "session": speed_card.get("detail"),
            "message": speed_card.get("message"),
            "urgent": bool(speed_card.get("urgent")),
        },
        "golf": {
            "to_par_last_5": _rounded(to_par),
            "best_sg_category": best_category,
            "rounds_tracked": _first_int(golf_card.get("message")),
            "message": golf_card.get("message"),
        },
        "other": other,
    }


def program(raw: dict | None) -> dict:
    """Aggregate stats for the active programme."""
    if not raw:
        return {"active": False}
    completed = _integer(raw.get("completedSessions"))
    total = _integer(raw.get("totalSessions"))
    remaining = total - completed if total is not None and completed is not None else None
    duration = _number(raw.get("trainingDuration"))
    return {
        "active": True,
        "name": raw.get("name"),
        "template": raw.get("template"),
        "stack_speed_mph": _rounded(raw.get("stackSpeed")),
        "driver_espeed_mph": _rounded(raw.get("espeed")),
        "distance_potential_yds": _integer(raw.get("distancePotential")),
        "grit_score": _rounded(raw.get("gritScore")),
        "sessions_completed": completed,
        "sessions_total": total,
        "sessions_remaining": remaining,
        "espeed_gained_mph": _rounded(raw.get("eSpeedGained")),
        "swings_taken": _integer(raw.get("swingsTaken")),
        "training_minutes": round(duration / 60) if duration is not None else None,
        "started": timestamp(raw.get("started")),
        "finished": timestamp(raw.get("finished")),
        "next": raw.get("nextId"),
    }


def lifetime(raw: dict | None) -> dict:
    raw = raw or {}
    return {
        "speed_gained_mph": _rounded(raw.get("speedGained")),
        "peak_espeed_mph": _rounded(raw.get("peakESpeed")),
        "lifetime_swings": _integer(raw.get("lifetimeSwings")),
        "programs_completed": _integer(raw.get("programCount")),
        "sessions_completed": _integer(raw.get("sessionCount")),
    }


def baseline(raw: dict | None) -> dict:
    raw = raw or {}
    return {
        "program": raw.get("programName"),
        "sessions_ahead": _integer(raw.get("sessionsAhead")),
        "driver_espeed_mph": _rounded(raw.get("driverESpeed")),
        "distance_potential_yds": _integer(raw.get("distancePotential")),
        "recommended_program": raw.get("selectedProgramName"),
        "recommended_sessions": _integer(raw.get("selectedProgramSessions")),
    }


def checkpoint(raw: dict | None) -> dict:
    if not raw:
        return {"found": False}
    window = raw.get("gritWindow") or {}
    return {
        "found": True,
        "id": raw.get("id"),
        "name": raw.get("name"),
        "template": raw.get("template"),
        "started": timestamp(raw.get("started")),
        "finished": timestamp(raw.get("finished")),
        "complete": bool(raw.get("finished")),
        "grit_window": {
            "start": timestamp(window.get("grit100")),
            "earliest": timestamp(window.get("grit100Min")),
            "latest": timestamp(window.get("grit100Max")),
            "min_days": _integer(window.get("minDays")),
            "max_days": _integer(window.get("maxDays")),
            "session": _integer(window.get("session")),
        }
        if window
        else None,
    }


def templates(raw: list | None) -> dict:
    programs: list[dict] = []
    for item in raw or []:
        if not isinstance(item, dict):
            continue
        identification = item.get("id") or item.get("template")
        if identification in ("Checkpoint",):
            continue
        phases = [
            {
                "phase": _integer(phase.get("phase")),
                "sessions": _integer(phase.get("sessionCount")),
            }
            for phase in item.get("Phases") or []
            if isinstance(phase, dict)
        ]
        sessions = [phase["sessions"] for phase in phases if phase["sessions"] is not None]
        programs.append(
            {
                "id": identification,
                "name": item.get("name"),
                "group": item.get("group"),
                "sessions": sum(sessions) if sessions else None,
                "custom_session_count": bool(item.get("allowCustomSessionCount")),
                "phases": phases,
            }
        )
    programs.sort(key=lambda p: (p.get("group") or "", p.get("name") or ""))
    return {"count": len(programs), "programs": programs}


def _category(name: str) -> str:
    return {
        "shortGame": "short_game",
        "short_game": "short_game",
        "driving": "driving",
        "approach": "approach",
        "putting": "putting",
    }.get(name, name)


def rounds(raw: dict | None) -> dict:
    raw = raw or {}
    rolling = raw.get("rolling5") or {}
    recent = [
        {
            "date": epoch_ms(item.get("started")),
            "course": item.get("courseName"),
            "score": _integer(item.get("score")),
            "par": _integer(item.get("par")),
            "to_par": _integer(item.get("scoreToPar")),
            "holes": _integer(item.get("thru") or item.get("totalHoles")),
            "sg_total": _rounded(item.get("sgTotal"), 2),
        }
        for item in raw.get("recentRounds") or []
        if isinstance(item, dict)
    ]
    categories = rolling.get("sgByCategory") or {}
    return {
        "total_rounds": _integer(raw.get("totalRounds")),
        "rolling_5": {
            "rounds_in_window": _integer(rolling.get("roundsInWindow")),
            "to_par": _rounded(rolling.get("avgScoreToPar")),
            "sg_total": _rounded(rolling.get("sgTotal"), 2),
            "sg_by_category": {
                _category(name): _rounded(value, 2) for name, value in sorted(categories.items())
            },
            "driving_distance_yds": _rounded(rolling.get("drivingDistanceYds"), 0),
            "fairways_hit_pct": _rounded(rolling.get("fairwaysHitPct")),
            "greens_in_regulation_pct": _rounded(rolling.get("greensInRegulationPct")),
            "putts_per_round": _rounded(rolling.get("puttsPerRound")),
        },
        "recent_rounds": recent,
    }


# --------------------------------------------------------------------------- #
# Firestore profile documents
# --------------------------------------------------------------------------- #
def last_session(profile_doc: dict | None) -> dict:
    """The set-by-set peak speeds kept on the profile for the latest session."""
    profile_doc = profile_doc or {}
    sets: list[dict] = []
    for item in profile_doc.get("recentSpeeds") or []:
        if not isinstance(item, dict):
            continue
        name = item.get("name") or ""
        parts = name.split(".")
        sets.append(
            {
                "club": parts[0] if parts else None,
                "arms": parts[1] if len(parts) > 1 else None,
                "intent": parts[2] if len(parts) > 2 else None,
                "grams": _integer(item.get("grams")),
                "speed_mph": _rounded(item.get("speed")),
            }
        )
    return {
        "date": profile_doc.get("latestSessionFinished"),
        "sets": sets,
        "set_count": len(sets),
    }


def profile(blob: dict, user: dict, profile_doc: dict, active_id: str) -> dict:
    name = profile_doc.get("name")
    if not name:
        name = " ".join(
            part for part in (profile_doc.get("nameFirst"), profile_doc.get("nameLast")) if part
        )
    driver_length = _number(profile_doc.get("currentDriverLength"))
    return {
        "account": {"email": blob.get("email"), "uid": blob.get("uid")},
        "profile": {
            "id": active_id,
            "name": name or None,
            "handicap": _number(profile_doc.get("handicap")),
            "age_group": profile_doc.get("ageGroup"),
            "dexterity": profile_doc.get("golfDexterity"),
            "driver": {
                "length_in": round(driver_length, 1) if driver_length is not None else None,
                "distance_yds": _integer(profile_doc.get("currentDrivingDistance")),
            },
        },
        "is_primary_profile": active_id == blob.get("uid"),
        "member_since": user.get("created"),
        "last_speed_session": profile_doc.get("latestSessionFinished"),
        "active_program": (profile_doc.get("activeProgram") or {}).get("name"),
    }


def access(verify: dict | None, user: dict | None) -> dict:
    verify = verify or {}
    user = user or {}
    return {
        "features": verify.get("features") or [],
        "speed_training": bool(verify.get("hasSpeedAccess")),
        "putting": bool(verify.get("hasPuttingAccess")),
        "premium_lifetime": bool(verify.get("isPremiumLifetime")),
        "expired": bool(verify.get("isExpired")),
        "coach": bool(verify.get("isCoach")),
        "student": bool(verify.get("isStudent")),
        "membership": {
            "speed_training_expires": user.get("speedTrainingExpires"),
            "speed_training_renews": user.get("speedTrainingRenews"),
            "premium_expires": user.get("premiumExpires"),
            "premium_renews": user.get("premiumRenews"),
        },
    }
