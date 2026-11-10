import pytest
from sqlalchemy import func, select

from app.models import Message


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_new_conversation_returns_reply_and_id(client, fake_openai):
    fake_openai.script("Hola, ¿en qué te ayudo?")

    response = client.post("/chat", json={"message": "Hola"})

    assert response.status_code == 200
    assert response.json()["reply"] == "Hola, ¿en qué te ayudo?"
    assert response.json()["conversation_id"]


def test_history_is_sent_to_the_model(client, fake_openai):
    fake_openai.script("Encantado, Paula", "Te llamas Paula")
    first = client.post("/chat", json={"message": "Me llamo Paula"}).json()

    client.post(
        "/chat",
        json={"message": "¿Cómo me llamo?", "conversation_id": first["conversation_id"]},
    )

    sent = fake_openai.requests[-1]["input"]
    assert sent == [
        {"role": "user", "content": "Me llamo Paula"},
        {"role": "assistant", "content": "Encantado, Paula"},
        {"role": "user", "content": "¿Cómo me llamo?"},
    ]


def test_unknown_conversation_returns_404(client):
    response = client.post(
        "/chat",
        json={"message": "Hola", "conversation_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert response.status_code == 404


def test_invalid_conversation_id_returns_422(client):
    response = client.post("/chat", json={"message": "Hola", "conversation_id": "nope"})
    assert response.status_code == 422


def test_empty_message_returns_422(client):
    response = client.post("/chat", json={"message": ""})
    assert response.status_code == 422


def test_nothing_is_saved_if_openai_fails(client, fake_openai, db):
    fake_openai.script(RuntimeError("OpenAI is down"))

    with pytest.raises(RuntimeError):
        client.post("/chat", json={"message": "Hola"})

    assert db.scalar(select(func.count()).select_from(Message)) == 0
