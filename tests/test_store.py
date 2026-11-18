from types import SimpleNamespace

from sqlalchemy import select

from app.models import EMBEDDING_DIMENSIONS, DocChunk
from app.rag.chunking import Chunk
from app.rag.store import replace_chunks


class FakeEmbeddings:
    """Stands in for client.embeddings: returns a made-up vector for each text."""

    def __init__(self):
        self.embeddings = self

    def create(self, model, input):
        vectors = [[float(i)] * EMBEDDING_DIMENSIONS for i in range(len(input))]
        return SimpleNamespace(data=[SimpleNamespace(embedding=v) for v in vectors])


def make_chunk(section: str) -> Chunk:
    return Chunk(
        source="https://posthog.com/pricing", title="Pricing", section=section, text=section
    )


def test_replace_chunks_stores_chunks_with_embeddings(db):
    chunks = [make_chunk("Free tier"), make_chunk("Discounts")]

    replace_chunks(db, FakeEmbeddings(), "fake-model", chunks)
    db.commit()

    stored = db.scalars(select(DocChunk).order_by(DocChunk.id)).all()
    assert [chunk.section for chunk in stored] == ["Free tier", "Discounts"]
    assert len(stored[1].embedding) == EMBEDDING_DIMENSIONS


def test_replace_chunks_removes_old_chunks(db):
    replace_chunks(db, FakeEmbeddings(), "fake-model", [make_chunk("Old")])
    db.commit()

    replace_chunks(db, FakeEmbeddings(), "fake-model", [make_chunk("New")])
    db.commit()

    assert [chunk.section for chunk in db.scalars(select(DocChunk))] == ["New"]
