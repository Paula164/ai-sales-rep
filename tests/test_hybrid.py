from app.models import EMBEDDING_DIMENSIONS, DocChunk
from app.rag import store
from app.rag.store import fuse, hybrid_chunks, keyword_chunks


def axis(i: int) -> list[float]:
    vector = [0.0] * EMBEDDING_DIMENSIONS
    vector[i] = 1.0
    return vector


def add_chunk(db, section: str, text: str, embedding: list[float]) -> None:
    db.add(
        DocChunk(
            source="https://posthog.com/pricing",
            title="Pricing",
            section=section,
            text=text,
            embedding=embedding,
        )
    )


def sections(chunks: list[DocChunk]) -> list[str]:
    return [chunk.section for chunk in chunks]


# fuse: pure maths, no database


def test_fuse_rewards_items_high_in_both_rankings():
    # "b" is 2nd in both lists; "a" and "c" are 1st in only one: two 2nd places beat one 1st
    assert fuse([["a", "b"], ["c", "b"]], limit=3, weights=[1.0, 1.0])[0] == "b"


def test_fuse_keeps_items_from_a_single_ranking():
    assert set(fuse([["a"], ["z"]], limit=5, weights=[1.0, 1.0])) == {"a", "z"}


def test_fuse_respects_limit():
    assert len(fuse([["a", "b", "c"], ["d", "e"]], limit=2, weights=[1.0, 1.0])) == 2


def test_fuse_ignores_a_ranking_with_zero_weight():
    # b is in both lists and would win; with weight 0 the second list doesn't count, so a wins
    assert fuse([["a", "b"], ["b"]], limit=2, weights=[1.0, 0.0]) == ["a", "b"]


# keyword_chunks and hybrid_chunks: real Postgres full-text search


def test_keyword_search_finds_exact_terms_in_any_language(db, monkeypatch):
    # 2 chunks: every word is in at least 50% of them, so use a threshold above that
    monkeypatch.setattr(store, "COMMON_WORD_SHARE", 0.6)
    add_chunk(db, "Platform Packages", "Boost: HIPAA BAA, SSO enforcement", axis(0))
    add_chunk(db, "Session replay", "Watch recordings of user sessions", axis(1))
    db.commit()

    # Spanish words don't match the English docs, but with OR the acronyms are enough
    assert sections(keyword_chunks(db, "¿Tenéis SSO y HIPAA?", limit=5)) == ["Platform Packages"]


def test_keyword_search_ignores_punctuation_only_queries(db):
    assert keyword_chunks(db, "¿?", limit=5) == []


def test_hybrid_finds_what_meaning_search_ranks_low(db, monkeypatch):
    # 2 chunks: every word is in at least 50% of them, so use a threshold above that
    monkeypatch.setattr(store, "COMMON_WORD_SHARE", 0.6)
    add_chunk(db, "Security", "Data must be handled securely", axis(0))
    add_chunk(db, "Platform Packages", "Boost: HIPAA BAA, SSO enforcement", axis(1))
    db.commit()

    question_embedding = axis(0)  # by meaning alone, "Security" wins
    found = hybrid_chunks(db, question_embedding, "SSO HIPAA", limit=2)

    assert sections(found)[0] == "Platform Packages"


def test_keyword_search_ignores_common_words(db, monkeypatch):
    # 2 chunks: every word is in at least 50% of them, so use a threshold above that
    monkeypatch.setattr(store, "COMMON_WORD_SHARE", 0.6)
    add_chunk(db, "Pricing", "PostHog has a free tier", axis(0))
    add_chunk(db, "Session replay", "At PostHog, we watch recordings of user sessions", axis(1))
    db.commit()

    # PostHog is in both chunks (100% > COMMON_WORD_SHARE),
    # so it's ignored and only 'free' is searched
    assert sections(keyword_chunks(db, "Is PostHog free?", limit=5)) == ["Pricing"]
