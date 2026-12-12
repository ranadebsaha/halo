import pytest

from app.schemas import Task

CHAT_PAYLOAD = {
    "task": Task.GUIDANCE.value,
    "messages": [{"role": "user", "content": "How should I prepare for a graduate SWE role?"}],
    "source_context": "JD requires DSA; playlist has 12 videos; NPTEL course listed.",
}


def test_chat_contract_for_every_task(signed_in_client):
    for task in Task:
        payload = {**CHAT_PAYLOAD, "task": task.value}
        response = signed_in_client.post("/api/chat", json=payload)
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["task"] == task.value
        assert body["mock"] is True
        assert isinstance(body["reply"], str) and body["reply"]


def test_chat_replies_are_deterministic(signed_in_client):
    first = signed_in_client.post("/api/chat", json=CHAT_PAYLOAD).json()["reply"]
    second = signed_in_client.post("/api/chat", json=CHAT_PAYLOAD).json()["reply"]
    assert first == second


@pytest.mark.parametrize(
    "override",
    [
        {"source_context": ""},
        {"messages": []},
        {"task": "not-a-task"},
    ],
)
def test_chat_rejects_invalid_payloads(signed_in_client, override):
    payload = {**CHAT_PAYLOAD, **override}
    response = signed_in_client.post("/api/chat", json=payload)
    assert response.status_code == 422
