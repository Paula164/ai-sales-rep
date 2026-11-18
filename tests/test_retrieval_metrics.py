import json
from pathlib import Path

from scripts.eval_retrieval import first_relevant_rank, hit_rate, mean_reciprocal_rank


def test_first_relevant_rank_is_one_based():
    found = ["pricing > Logs", "pricing > Session replay", "pricing > Surveys"]
    assert first_relevant_rank(found, ["pricing > Session replay"]) == 2


def test_any_expected_chunk_counts():
    found = ["a", "b", "c"]
    assert first_relevant_rank(found, ["c", "b"]) == 2


def test_missing_chunk_has_no_rank():
    assert first_relevant_rank(["a", "b"], ["z"]) is None


def test_hit_rate_counts_ranks_within_k():
    ranks = [1, 2, 4, None]
    assert hit_rate(ranks, 1) == 0.25
    assert hit_rate(ranks, 3) == 0.5
    assert hit_rate(ranks, 5) == 0.75


def test_mrr_averages_reciprocal_ranks():
    # (1/1 + 1/2 + 0) / 3 = 0.5
    assert mean_reciprocal_rank([1, 2, None]) == 0.5


def test_every_expected_chunk_exists_in_the_docs():
    """Catches typos in evals/retrieval_questions.json before they ruin the metrics."""
    from app.rag.chunking import load_chunks

    existing = {
        f"{c.source.removeprefix('https://posthog.com/')} > {c.section}" for c in load_chunks()
    }
    questions = json.loads(Path("evals/retrieval_questions.json").read_text(encoding="utf-8"))
    missing = [key for q in questions for key in q["expected"] if key not in existing]
    assert missing == []
