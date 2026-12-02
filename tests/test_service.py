from __future__ import annotations

from stack_system_mcp import service


class FakeClient:
    def __init__(self, documents: dict, uid: str = "uid-1") -> None:
        self.blob = {"uid": uid}
        self.documents = documents

    def document(self, path: str):
        return self.documents.get(path)


def test_context_uses_the_active_profile() -> None:
    client = FakeClient(
        {
            "users/uid-1": {"activeProfileId": "profile-2"},
            "profiles/profile-2": {"name": "Sam Example"},
        }
    )
    context = service._context(client)
    assert context["active_id"] == "profile-2"
    assert context["profile"]["name"] == "Sam Example"


def test_context_falls_back_to_the_account_uid() -> None:
    client = FakeClient({"users/uid-1": {}, "profiles/uid-1": {"name": "Alex Example"}})
    context = service._context(client)
    assert context["active_id"] == "uid-1"
    assert context["profile"]["name"] == "Alex Example"
