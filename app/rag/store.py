from collections import defaultdict

from openai import OpenAI
from sqlalchemy import cast, delete, func, select, text
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.orm import Session

from app.models import DocChunk
from app.rag.chunking import Chunk

FUSION_K = 60  # standard RRF constant: softens the gap between 1st and 2nd place
WORDS_WEIGHT = (
    0.25  # word search counts a quarter of meaning search in hybrid (see baseline 2026-11-22)
)
HYBRID_CANDIDATES = 20  # how many chunks each search contributes before fusing
COMMON_WORD_SHARE = 0.3  # words in more chunks than this share are ignored
# Rare words of a query as an OR search; NULL if every word is common
RARE_TERMS_SQL = """SELECT to_tsquery('simple', string_agg(quote_literal(lexeme), ' | '))
        FROM unnest(to_tsvector('english', :query))
        WHERE lexeme NOT IN (
        SELECT word FROM ts_stat($$SELECT to_tsvector('english', text) FROM doc_chunks$$)
        WHERE ndoc > (SELECT count(*) FROM doc_chunks) * :share)"""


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

    Word search only weighs WORDS_WEIGHT: it helps with clean queries with exact terms
    (like "SSO HIPAA"), but adds noise to the agent's long real queries:
    see evals/baselines/2026-11-22_retrieval_words_weight.json.
    """
    [query_embedding] = embed_texts(client, model, [query])
    return hybrid_chunks(session, query_embedding, query, limit)


def nearest_chunks(session: Session, embedding: list[float], limit: int) -> list[DocChunk]:
    """The `limit` chunks whose embeddings are closest to `embedding`."""
    distance = DocChunk.embedding.cosine_distance(embedding)
    return list(session.scalars(select(DocChunk).order_by(distance).limit(limit)))


def keyword_chunks(session: Session, query: str, limit: int) -> list[DocChunk]:
    """The `limit` chunks sharing the most words with `query` (Postgres full-text search).

    Words found in more than COMMON_WORD_SHARE of the chunks (like "posthog") are
    dropped: they match almost everything. The remaining words are joined with OR,
    so a chunk matches if it has any of them.
    If no rare words are found, returns [] and hybrid search relies on vector search.
    """
    terms = session.scalar(text(RARE_TERMS_SQL), {"query": query, "share": COMMON_WORD_SHARE})
    if not terms:
        return []
    terms = cast(terms, TSQUERY)
    document = func.to_tsvector("english", DocChunk.text)
    return list(
        session.scalars(
            select(DocChunk)
            .where(document.op("@@")(terms))
            .order_by(func.ts_rank(document, terms).desc())
            .limit(limit)
        )
    )


def fuse[T](rankings: list[list[T]], limit: int, weights: list[float]) -> list[T]:
    """Reciprocal Rank Fusion: merge several rankings using only positions.

    Each item scores weight / (FUSION_K + position) in every ranking it appears in;
    items near the top of several rankings win. `weights` has one weight per ranking:
    1.0 counts normally, 0.5 counts half, 0.0 ignores that ranking.
    """
    scores: dict[T, float] = defaultdict(float)
    for ranking, weight in zip(rankings, weights, strict=True):
        for position, item in enumerate(ranking, start=1):
            scores[item] += weight / (FUSION_K + position)
    return sorted(scores, key=scores.get, reverse=True)[:limit]


def hybrid_chunks(
    session: Session, embedding: list[float], query: str, limit: int
) -> list[DocChunk]:
    """Meaning search + word search, fused with RRF."""
    by_meaning = nearest_chunks(session, embedding, HYBRID_CANDIDATES)
    by_words = keyword_chunks(session, query, HYBRID_CANDIDATES)
    return fuse([by_meaning, by_words], limit, weights=[1.0, WORDS_WEIGHT])
