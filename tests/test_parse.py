from __future__ import annotations

import pytest

from stack_system_mcp import parse

from . import fixtures


def test_home_maps_the_speed_and_golf_cards() -> None:
    result = parse.home(fixtures.HOME)
    assert result["program"] == "Test Spectrum · Session 2 of 12"
    assert result["speed"] == {
        "stack_speed_mph": 101.0,
        "grit_score": 88.0,
        "session": "Session 2 of 12",
        "message": "Train today if possible.",
        "urgent": True,
    }
    assert result["golf"]["to_par_last_5"] == 2.1
    assert result["golf"]["best_sg_category"] == "Approach"
    assert result["golf"]["rounds_tracked"] == 12
    assert result["other"]["wedging"]["headline"] == "Dial Your Distance Control"


def test_program_summarises_the_active_programme() -> None:
    result = parse.program(fixtures.PROGRAM)
    assert result["active"] is True
    assert result["name"] == "Test Spectrum"
    assert result["sessions_completed"] == 2
    assert result["sessions_total"] == 12
    assert result["sessions_remaining"] == 10
    assert result["stack_speed_mph"] == 101.0
    assert result["driver_espeed_mph"] == 110.2
    assert result["distance_potential_yds"] == 265
    assert isinstance(result["distance_potential_yds"], int)
    assert result["training_minutes"] == 30
    assert result["started"] == "2023-11-14T22:13:20+00:00"
    assert result["finished"] is None


def test_program_without_an_active_programme() -> None:
    assert parse.program(None) == {"active": False}


def test_lifetime_and_baseline_round_and_keep_units() -> None:
    life = parse.lifetime(fixtures.LIFETIME)
    assert life["speed_gained_mph"] == 9.9
    assert life["peak_espeed_mph"] == 112.3
    assert life["programs_completed"] == 2

    base = parse.baseline(fixtures.BASELINE)
    assert base["driver_espeed_mph"] == 100.1
    assert base["distance_potential_yds"] == 240
    assert base["recommended_sessions"] == 12


def test_checkpoint_includes_the_grit_window() -> None:
    result = parse.checkpoint(fixtures.CHECKPOINT)
    assert result["complete"] is True
    assert result["name"] == "Baseline"
    assert result["grit_window"]["min_days"] == 2
    assert result["grit_window"]["latest"] == "2023-11-24T04:26:40+00:00"


def test_templates_filter_the_checkpoint_and_sum_phases() -> None:
    result = parse.templates(fixtures.TEMPLATES)
    assert result["count"] == 2
    ids = {item["id"] for item in result["programs"]}
    assert ids == {"Flex", "Foundation"}
    flex = next(item for item in result["programs"] if item["id"] == "Flex")
    assert flex["sessions"] == 6
    assert flex["custom_session_count"] is True


def test_rounds_normalises_category_names_and_dates() -> None:
    result = parse.rounds(fixtures.ROUNDS)
    assert result["total_rounds"] == 12
    assert result["rolling_5"]["sg_by_category"]["short_game"] == 0.79
    assert result["rolling_5"]["sg_total"] == -2.35
    recent = result["recent_rounds"][0]
    assert recent["date"] == "2023-11-14T22:13:20+00:00"
    assert recent["holes"] == 18
    assert recent["sg_total"] == -1.23


def test_last_session_parses_set_names() -> None:
    result = parse.last_session(fixtures.PROFILE)
    assert result["set_count"] == 2
    first = result["sets"][0]
    assert first == {
        "club": "standard",
        "arms": "both",
        "intent": "max",
        "grams": 195,
        "speed_mph": 101.0,
    }


def test_profile_and_access() -> None:
    result = parse.profile(fixtures.BLOB, fixtures.USER, fixtures.PROFILE, "profile-1")
    assert result["profile"]["name"] == "Alex Example"
    assert result["profile"]["handicap"] == 8.0
    assert result["profile"]["driver"]["length_in"] == 45.2
    assert result["is_primary_profile"] is False
    assert result["active_program"] == "Test Spectrum"

    access = parse.access(fixtures.VERIFY, fixtures.USER)
    assert access["speed_training"] is True
    assert access["putting"] is False
    assert access["membership"]["speed_training_expires"] == "2027-01-10T15:53:01Z"


def test_decode_value_handles_nested_maps_and_arrays() -> None:
    value = {
        "mapValue": {
            "fields": {
                "name": {"stringValue": "Alex"},
                "count": {"integerValue": "3"},
                "tags": {"arrayValue": {"values": [{"stringValue": "a"}, {"nullValue": None}]}},
                "missing": {"nullValue": None},
            }
        }
    }
    assert parse.decode_value(value) == {
        "name": "Alex",
        "count": 3,
        "tags": ["a", None],
        "missing": None,
    }


@pytest.mark.parametrize("value", [None, {}, {"unknown": {"x": 1}}])
def test_decode_value_ignores_unknown_shapes(value) -> None:
    assert parse.decode_value(value) is None
