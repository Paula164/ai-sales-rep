"""Measure how well search finds the right chunk for each question in
evals/retrieval_questions.json.

Run it with: uv run python -m scripts.eval_retrieval
Only the search is evaluated (no chat model). Two methods, by meaning only (vector) and
meaning + words fused with RRF (hybrid), each searching with two texts: the lead's own
question and the short English query the agent would write.
"""

import json
from pathlib import Path

from openai import OpenAI
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_engine
from app.models import DocChunk
from app.rag.store import embed_texts, hybrid_chunks, nearest_chunks

QUESTIONS = Path("evals/retrieval_questions.json")
OUTPUT = Path("evals/results/retrieval.json")
TOP_K = 5  # how many chunks we look at per question
BASE_URL = "https://posthog.com/"


def chunk_key(chunk: DocChunk) -> str:
    """ "pricing > Session replay": how questions name their expected chunks."""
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


def metrics(ranks: list[int | None]) -> dict[str, float]:
    return {
        "hit_rate@1": hit_rate(ranks, 1),
        "hit_rate@3": hit_rate(ranks, 3),
        "hit_rate@5": hit_rate(ranks, 5),
        "mrr@5": mean_reciprocal_rank(ranks),
    }


# What we search with: the lead's own words, or the short English query the agent writes
TEXTS = {"question": "lead's question", "query": "agent's query"}
SEARCHES = {
    "vector": lambda session, text, embedding: nearest_chunks(session, embedding, TOP_K),
    "hybrid": lambda session, text, embedding: hybrid_chunks(session, embedding, text, TOP_K),
}
COMBOS = [(text, method) for text in TEXTS for method in SEARCHES]  # 4 columns


def main() -> None:
    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key.get_secret_value())
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    # One API call for every text; each method reuses the same embeddings, so the comparison is fair
    all_texts = [q[text] for text in TEXTS for q in questions]
    vectors = iter(embed_texts(client, settings.embedding_model, all_texts))
    embeddings = {text: [next(vectors) for _ in questions] for text in TEXTS}

    rows = []
    print(
        "  ".join(f"{t[:5]}/{m}" for t, m in COMBOS)
        + f"   (rank of the expected chunk, - = not in top {TOP_K})"
    )
    with Session(get_engine()) as session:
        for i, question in enumerate(questions):
            row = {**question}
            for text, method in COMBOS:
                chunks = SEARCHES[method](session, question[text], embeddings[text][i])
                found = [chunk_key(chunk) for chunk in chunks]
                row[f"{text}/{method}"] = {
                    "found": found,
                    "rank": first_relevant_rank(found, question["expected"]),
                }
            rows.append(row)
            ranks = [row[f"{t}/{m}"]["rank"] or "-" for t, m in COMBOS]
            print("  ".join(f"{r:>12}" for r in ranks) + f"   {question['query']}")

    print(f"\n{'':12}" + "".join(f"{t[:5] + '/' + m:>14}" for t, m in COMBOS))
    results = {f"{t}/{m}": metrics([row[f"{t}/{m}"]["rank"] for row in rows]) for t, m in COMBOS}
    for name in results["question/vector"]:
        print(f"{name:12}" + "".join(f"{results[combo][name]:14.2f}" for combo in results))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps({"metrics": results, "questions": rows}, ensure_ascii=False, indent=2)
    )


if __name__ == "__main__":
    main()
