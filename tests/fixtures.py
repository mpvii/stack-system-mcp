"""Invented payloads. No real account, club, course, id or email belongs here."""

from __future__ import annotations

HOME = {
    "cards": {
        "speed": {
            "metrics": [
                {"value": "101", "raw": 101, "unitKind": "speed", "label": "Stack Speed"},
                {"value": "88", "unit": "%", "label": "Grit score"},
            ],
            "message": "Train today if possible.",
            "detail": "Session 2 of 12",
            "urgent": True,
            "cta": "Start Session",
        },
        "stats": {
            "metrics": [
                {"value": "+2.1", "label": "To par · last 5"},
                {"value": "+0.4", "label": "Best SG category: Approach"},
            ],
            "message": "12 rounds tracked",
            "cta": "Enter Round",
        },
        "wedging": {
            "metrics": [{"value": "0", "label": "Shots hit · 30 days"}],
            "headline": "Dial Your Distance Control",
            "message": "Waiting for Baseline",
        },
        "putting": {
            "metrics": [{"value": "0", "label": "Putts hit · 30 days"}],
            "message": "Nothing in the last 30 days",
            "detail": None,
        },
        "practice": {
            "metrics": [{"value": "0", "label": "Shots hit · 30 days"}],
            "headline": "Full Swing Performance",
            "message": "Track Your First Session",
        },
        "learning": {
            "video": {"videoId": "example", "vimeoId": "1", "title": "Example"},
            "message": "Watch this next.",
        },
    },
    "header": {"programLabel": "Test Spectrum · Session 2 of 12"},
}

PROGRAM = {
    "stackSpeed": 101,
    "espeed": 110.25,
    "distancePotential": 265,
    "grit": [88, 87, 86],
    "gritScore": 87.0,
    "trainingDuration": 1800.0,
    "swingsTaken": 40,
    "completedSessions": 2,
    "totalSessions": 12,
    "completedAltSessions": 0,
    "name": "Test Spectrum",
    "template": "Test Spectrum",
    "started": {"_seconds": 1_700_000_000, "_nanoseconds": 0},
    "finished": None,
    "prevId": "checkpoint-1",
    "prevFinished": {"_seconds": 1_699_000_000, "_nanoseconds": 0},
    "nextId": "Checkpoint",
    "eSpeedGained": 1.5,
    "maxIntentGrams": 195,
}

LIFETIME = {
    "speedGained": 9.876,
    "peakESpeed": 112.34,
    "lifetimeSwings": 321,
    "programCount": 2,
    "sessionCount": 24,
}

BASELINE = {
    "programName": "Test Spectrum",
    "sessionsAhead": 12,
    "driverESpeed": 100.06,
    "distancePotential": 240,
    "selectedProgramName": "Test Spectrum",
    "selectedProgramSessions": 12,
}

CHECKPOINT = {
    "id": "checkpoint-1",
    "template": "Checkpoint",
    "name": "Baseline",
    "started": {"_seconds": 1_699_000_000, "_nanoseconds": 0},
    "finished": {"_seconds": 1_699_001_000, "_nanoseconds": 0},
    "gritWindow": {
        "grit100": {"_seconds": 1_700_000_000, "_nanoseconds": 0},
        "grit100Min": {"_seconds": 1_699_900_000, "_nanoseconds": 0},
        "grit100Max": {"_seconds": 1_700_800_000, "_nanoseconds": 0},
        "minDays": 2,
        "maxDays": 14,
        "session": 2,
    },
    "canceled": None,
    "deleted": None,
}

TEMPLATES = [
    {
        "id": "Checkpoint",
        "template": "Checkpoint",
        "name": "Checkpoint",
        "group": "",
        "Phases": [{"phase": 1, "sessionCount": 1}],
        "allowCustomSessionCount": None,
    },
    {
        "id": "Flex",
        "template": "Flex",
        "name": "Flex",
        "group": "Creative",
        "allowCustomSessionCount": True,
        "Phases": [
            {"phase": 1, "sessionCount": 3},
            {"phase": 2, "sessionCount": 3},
        ],
    },
    {
        "id": "Foundation",
        "template": "Foundation",
        "name": "Foundation",
        "group": "Standard",
        "allowCustomSessionCount": False,
        "Phases": [{"phase": 1, "sessionCount": 18}],
    },
]

ROUNDS = {
    "totalRounds": 12,
    "rolling5": {
        "roundsInWindow": 5,
        "sgTotal": -2.345,
        "sgByCategory": {
            "driving": -1.2,
            "approach": 0.456,
            "shortGame": 0.789,
            "putting": -0.5,
        },
        "drivingDistanceYds": 231.45,
        "fairwaysHitPct": 50.0,
        "greensInRegulationPct": 44.4,
        "puttsPerRound": 31.2,
        "avgScoreToPar": 2.1,
    },
    "recentRounds": [
        {
            "id": "round-1",
            "courseName": "Test Park",
            "started": 1_700_000_000_000,
            "finished": 1_700_010_000_000,
            "totalHoles": 18,
            "thru": None,
            "par": 70,
            "score": 74,
            "scoreToPar": 4,
            "sgTotal": -1.234,
        }
    ],
}

VERIFY = {
    "hasSpeedAccess": True,
    "hasPuttingAccess": False,
    "isCoach": False,
    "isStudent": False,
    "isPremiumLifetime": False,
    "isExpired": False,
    "features": ["speed", "stats"],
}

USER = {
    "_id": "uid-1",
    "email": "alex@example.invalid",
    "created": "2025-01-02T03:04:05Z",
    "activeProfileId": "profile-1",
    "speedTrainingExpires": "2027-01-10T15:53:01Z",
    "speedTrainingRenews": "2027-01-10T15:53:01Z",
    "premiumExpires": "2027-01-10T15:53:01Z",
    "premiumRenews": "2027-01-10T15:53:01Z",
}

PROFILE = {
    "_id": "profile-1",
    "name": "Alex Example",
    "nameFirst": "Alex",
    "nameLast": "Example",
    "handicap": 8,
    "ageGroup": "Adult",
    "golfDexterity": "Right",
    "currentDriverLength": 45.25,
    "currentDrivingDistance": 250,
    "latestSessionFinished": "2026-11-06T19:05:33.053Z",
    "activeProgram": {"name": "Test Spectrum", "template": "Test Spectrum"},
    "recentSpeeds": [
        {"grams": 195, "name": "standard.both.max", "speed": 101},
        {"grams": 0, "name": "gamer.both.max", "speed": 109},
    ],
}

BLOB = {
    "uid": "uid-1",
    "email": "alex@example.invalid",
    "display_name": "Alex Example",
    "api_key": "test-public-key",
    "access_token": "test-access-token",
    "refresh_token": "test-refresh-token",
    "expires_at": 9_999_999_999_999,
    "saved_at": "2026-01-01T00:00:00+00:00",
}
