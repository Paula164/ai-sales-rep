import re
from collections import defaultdict

from openai import OpenAI
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import DocChunk
from app.rag.chunking import Chunk

FUSION_K = 60  # standard RRF constant: softens the gap between 1st and 2nd place
HYBRID_CANDIDATES = 20  # how many chunks each search contributes before fusing


def embed_texts(client: OpenAI, model: str, texts: list[str]) -> list[list[float]]:
    """Turn each text into a vector. One API call for all of them."""
    response = client.embeddings.create(model=model, input=texts)
    return [item.embedding for item in response.data]


def replace_chunks(session: Session, client: OpenAI, model: str, chunks: list[Chunk]) -> int:
    """Delete the stored chunks and save these ones with their embeddings."""
    embeddings = embed_texts(client, model, [chunk.text for chunk in chunks])
    session.execute(delete(DocChunk))
    session.add_all(
        DocChunk(
            source=chunk.source,
            title=chunk.title,
            section=chunk.section,
            text=chunk.text,
            embedding=embedding,
        )
        for chunk, embedding in zip(chunks, embeddings, strict=True)
    )
    return len(chunks)


def search_chunks(
    session: Session, client: OpenAI, model: str, query: str, limit: int
) -> list[DocChunk]:
    """The `limit` best chunks for `query`: hybrid search (meaning + words, fused with RRF).

    Hybrid beats meaning-only search for the agent's short English queries (exact terms
    like "SSO HIPAA"), but is worse for queries in another language than the docs:
    see evals/baselines/2026-11-12_retrieval_hybrid.json.
    """
    [query_embedding] = embed_texts(client, model, [query])
    return hybrid_chunks(session, query_embedding, query, limit)


def nearest_chunks(session: Session, embedding: list[float], limit: int) -> list[DocChunk]:
    """The `limit` chunks whose embeddings are closest to `embedding`."""
    distance = DocChunk.embedding.cosine_distance(embedding)
    return list(session.scalars(select(DocChunk).order_by(distance).limit(limit)))


def keyword_chunks(session: Session, query: str, limit: int) -> list[DocChunk]:
    """The `limit` chunks sharing the most words with `query` (Postgres full-text search).

    Words are joined with OR, so a chunk matches if it has any of them. The word lists
    are computed on every search: fine for ~100 chunks; with millions we would store
    them in an indexed tsvector column.
    """
    words = re.findall(r"\w+", query)
    if not words:
        return []
    terms = func.websearch_to_tsquery("english", " OR ".join(words))
    document = func.to_tsvector("english", DocChunk.text)
    return list(
        session.scalars(
            select(DocChunk)
            .where(document.op("@@")(terms))
            .order_by(func.ts_rank(document, terms).desc())
            .limit(limit)
        )
    )


def fuse[T](rankings: list[list[T]], limit: int) -> list[T]:
    """Reciprocal Rank Fusion: merge several rankings using only positions.

    Each item scores 1 / (FUSION_K + position) in every ranking it appears in;
    items near the top of several rankings win.
    """
    scores: dict[T, float] = defaultdict(float)
    for ranking in rankings:
        for position, item in enumerate(ranking, start=1):
            scores[item] += 1 / (FUSION_K + position)
    return sorted(scores, key=scores.get, reverse=True)[:limit]


def hybrid_chunks(
    session: Session, embedding: list[float], query: str, limit: int
) -> list[DocChunk]:
    """Meaning search + word search, fused with RRF."""
    by_meaning = nearest_chunks(session, embedding, HYBRID_CANDIDATES)
    by_words = keyword_chunks(session, query, HYBRID_CANDIDATES)
    return fuse([by_meaning, by_words], limit)
