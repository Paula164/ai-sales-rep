from app.models import EMBEDDING_DIMENSIONS, DocChunk
from app.rag import store
from tests.fakes import tool_call


def axis(i: int) -> list[float]:
    """A vector pointing along dimension i: easy to reason about distances."""
    vector = [0.0] * EMBEDDING_DIMENSIONS
    vector[i] = 1.0
    return vector


def add_chunk(db, section: str, embedding: list[float]) -> None:
    db.add(
        DocChunk(
            source=f"https://posthog.com/{section}",
            title="Docs",
            section=section,
            text=f"Docs > {section}",
            embedding=embedding,
        )
    )


def test_search_docs_returns_closest_chunks_first(client, fake_openai, db):
    add_chunk(db, "free-trial", axis(0))
    add_chunk(db, "install", axis(1))
    db.commit()
    fake_openai.embeddings.vector = [0.9, 0.1] + [0.0] * (EMBEDDING_DIMENSIONS - 2)
    fake_openai.script(
        [tool_call("search_docs", query="free trial")],
        "Sí, puedes usarlo gratis.",
    )

    client.post("/chat", json={"message": "¿Hay prueba gratis?"})

    results = fake_openai.last_tool_results()[-1]["results"]
    assert [result["section"] for result in results] == ["free-trial", "install"]
    assert results[0]["source"] == "https://posthog.com/free-trial"


def test_search_embeds_the_model_query_not_the_user_message(client, fake_openai, db):
    add_chunk(db, "pricing", axis(0))
    db.commit()
    fake_openai.embeddings.vector = axis(0)
    fake_openai.script(
        [tool_call("search_docs", query="session replay pricing")],
        "Cuesta...",
    )

    client.post("/chat", json={"message": "¿Y eso cuánto me costaría?"})

    assert fake_openai.embeddings.inputs == ["session replay pricing"]


def test_search_docs_also_matches_exact_words(client, fake_openai, db, monkeypatch):
    # 2 chunks: every word is in at least 50% of them, so use a threshold above that
    monkeypatch.setattr(store, "COMMON_WORD_SHARE", 0.6)
    add_chunk(db, "security", axis(0))
    db.add(
        DocChunk(
            source="https://posthog.com/pricing",
            title="Pricing",
            section="platform-packages",
            text="Boost: HIPAA BAA, SSO enforcement",
            embedding=axis(1),
        )
    )
    db.commit()
    fake_openai.embeddings.vector = axis(0)  # by meaning alone, "security" would win
    fake_openai.script(
        [tool_call("search_docs", query="SSO HIPAA")],
        "Sí, en el paquete Boost.",
    )

    client.post("/chat", json={"message": "¿Tenéis SSO y HIPAA?"})

    results = fake_openai.last_tool_results()[-1]["results"]
    assert results[0]["section"] == "platform-packages"
