from __future__ import annotations

from stack_system_mcp import session


def test_capture_reads_the_indexeddb_auth_record() -> None:
    capture = {
        "idb": [
            {
                "fbase_key": "firebase:authUser:test-public-key:[DEFAULT]",
                "value": {
                    "uid": "uid-1",
                    "email": "alex@example.invalid",
                    "displayName": "Alex Example",
                    "stsTokenManager": {
                        "refreshToken": "refresh",
                        "accessToken": "access",
                        "expirationTime": 1234,
                    },
                },
            }
        ],
        "local": [],
    }

    blob = session._blob_from_capture(capture)

    assert blob is not None
    assert blob["uid"] == "uid-1"
    assert blob["api_key"] == "test-public-key"
    assert blob["access_token"] == "access"
    assert blob["refresh_token"] == "refresh"
    assert blob["expires_at"] == 1234


def test_capture_reads_a_localstorage_json_value() -> None:
    capture = {
        "idb": [],
        "local": [
            {
                "key": "firebase:authUser:another-key:[DEFAULT]",
                "value": (
                    '{"uid":"uid-2","email":"sam@example.invalid",'
                    '"stsTokenManager":{"refreshToken":"r","accessToken":"a",'
                    '"expirationTime":99}}'
                ),
            }
        ],
    }

    blob = session._blob_from_capture(capture)
    assert blob is not None
    assert blob["uid"] == "uid-2"
    assert blob["api_key"] == "another-key"


def test_capture_ignores_unrelated_entries_and_incomplete_records() -> None:
    capture = {
        "idb": [{"fbase_key": "firebase:host:example", "value": "x"}],
        "local": [
            {
                "key": "firebase:authUser:key:[DEFAULT]",
                "value": json_without_tokens(),
            }
        ],
    }
    assert session._blob_from_capture(capture) is None


def json_without_tokens() -> str:
    return '{"uid":"uid-3","stsTokenManager":{"accessToken":"a"}}'
