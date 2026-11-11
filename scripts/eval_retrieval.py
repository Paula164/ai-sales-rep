"""Measure how well search finds the right chunk for each question in evals/retrieval_questions.json.

Run it with: uv run python -m scripts.eval_retrieval
Only the search is evaluated (no chat model): question -> embedding -> nearest chunks.
"""

import json
from pathlib import Path

from openai import OpenAI
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_engine
from app.models import DocChunk
from app.rag.store import embed_texts, nearest_chunks

QUESTIONS = Path("evals/retrieval_questions.json")
OUTPUT = Path("evals/results/retrieval.json")
TOP_K = 5  # how many chunks we look at per question
BASE_URL = "https://posthog.com/"


def chunk_key(chunk: DocChunk) -> str:
    """"pricing > Session replay": how questions name their expected chunks."""
    return f"{chunk.source.removeprefix(BASE_URL)} > {chunk.section}"


def first_relevant_rank(found: list[str], expected: list[str]) -> int | None:
    """Position (1 = first) of the first expected chunk in the results, or None if missing."""
    for position, key in enumerate(found, start=1):
        if key in expected:
            return position
    return None


def hit_rate(ranks: list[int | None], k: int) -> float:
    """Share of questions whose expected chunk is in the top k."""
    return sum(rank is not None and rank <= k for rank in ranks) / len(ranks)


def mean_reciprocal_rank(ranks: list[int | None]) -> float:
    """Average of 1/rank: 1 if always first, 0.5 if always second, 0 if never found."""
    return sum(1 / rank if rank else 0 for rank in ranks) / len(ranks)


def main() -> None:
    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key.get_secret_value())
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    embeddings = embed_texts(client, settings.embedding_model, [q["question"] for q in questions])

    rows = []
    with Session(get_engine()) as session:
        for question, embedding in zip(questions, embeddings, strict=True):
            found = [chunk_key(chunk) for chunk in nearest_chunks(session, embedding, TOP_K)]
            rank = first_relevant_rank(found, question["expected"])
            rows.append({**question, "found": found, "rank": rank})
            print(f"{rank or '-':>2}  {question['question']}")
            if rank != 1:
                print(f"      top 1: {found[0]}")

    ranks = [row["rank"] for row in rows]
    metrics = {
        "hit_rate@1": hit_rate(ranks, 1),
        "hit_rate@3": hit_rate(ranks, 3),
        "hit_rate@5": hit_rate(ranks, 5),
        "mrr@5": mean_reciprocal_rank(ranks),
    }
    print("\n" + "  ".join(f"{name}={value:.2f}" for name, value in metrics.items()))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps({"metrics": metrics, "questions": rows}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
