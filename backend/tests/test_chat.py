"""POST /api/chat: a fake workflow instead of the real graph (no OpenAI, MCP or Postgres)."""

from __future__ import annotations

import pytest

from tests.fakes import FakeWorkflow, make_client

DATA_STATE = {"route": "data", "sql": "SELECT 1", "answer": "R$ 6,155,806.98"}


def test_health() -> None:
    with make_client(FakeWorkflow(DATA_STATE)) as client:
        assert client.get("/health").json() == {"status": "ok"}


def test_chat_returns_answer_and_sql() -> None:
    workflow = FakeWorkflow(DATA_STATE)
    with make_client(workflow) as client:
        response = client.post(
            "/api/chat", json={"question": "Revenue in 2017?", "thread_id": "t1"}
        )

    assert response.status_code == 200
    assert response.json() == {"thread_id": "t1", "answer": "R$ 6,155,806.98", "sql": "SELECT 1"}
    assert workflow.calls == [
        ({"question": "Revenue in 2017?"}, {"configurable": {"thread_id": "t1"}})
    ]


def test_chat_without_thread_id_starts_new_conversation() -> None:
    workflow = FakeWorkflow(DATA_STATE)
    with make_client(workflow) as client:
        first = client.post("/api/chat", json={"question": "q"}).json()
        second = client.post("/api/chat", json={"question": "q"}).json()

    assert first["thread_id"] != second["thread_id"]
    _, config = workflow.calls[0]
    assert config["configurable"]["thread_id"] == first["thread_id"]


def test_chat_hides_sql_left_from_earlier_turn() -> None:
    # docs route this turn, but the state still holds sql from the previous data turn
    workflow = FakeWorkflow({"route": "docs", "sql": "SELECT old", "answer": "AOV is ..."})
    with make_client(workflow) as client:
        body = client.post("/api/chat", json={"question": "What is AOV?"}).json()

    assert body["sql"] is None


@pytest.mark.parametrize("payload", [{}, {"question": ""}, {"question": "q", "thread_id": ""}])
def test_chat_rejects_invalid_request(payload: dict) -> None:
    workflow = FakeWorkflow(DATA_STATE)
    with make_client(workflow) as client:
        response = client.post("/api/chat", json=payload)

    assert response.status_code == 422
    assert workflow.calls == []
