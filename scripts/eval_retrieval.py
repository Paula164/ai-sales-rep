"""Measure how well search finds the right chunk for each question in
evals/retrieval_questions.json.

Run it with: uv run python -m scripts.eval_retrieval
Only the search is evaluated (no chat model). Two methods, by meaning only (vector) and
meaning + words fused with RRF (hybrid), each searching with: the lead's own question, the
short English hand-written query, and the query Luna wrote in each batch of
evals/luna_queries.json (luna1, luna2, ...; see scripts/generate_queries.py).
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
LUNA_QUERIES = Path("evals/luna_queries.json")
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


# What we search with: the lead's own words and the short English hand-written query,
# the model generated query is added in main().
TEXTS = {"question": "lead's question", "query": "hand-written query"}
SEARCHES = {
    "vector": lambda session, text, embedding: nearest_chunks(session, embedding, TOP_K),
    "hybrid": lambda session, text, embedding: hybrid_chunks(session, embedding, text, TOP_K),
}


def main() -> None:
    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key.get_secret_value())
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    luna = json.loads(LUNA_QUERIES.read_text(encoding="utf-8"))
    texts = dict(TEXTS)  # a copy: question and query, then one entry per Luna batch
    for n, batch in enumerate(luna["batches"], start=1):
        name = f"luna{n}"  # "luna1", "luna2", ...
        texts[name] = f"Luna's query, batch {n}"
        query_of = {q["question"]: q["query"] for q in batch}  # question → Luna's query
        for q in questions:
            q[name] = query_of[q["question"]]  # add this batch's query to each question
    combos = [(text, method) for text in texts for method in SEARCHES]
    # One API call for every text; each method reuses the same embeddings, so the comparison is fair
    all_texts = [q[text] for text in texts for q in questions]
    vectors = iter(embed_texts(client, settings.embedding_model, all_texts))
    embeddings = {text: [next(vectors) for _ in questions] for text in texts}

    rows = []
    print(
        "  ".join(f"{t[:5]}/{m}" for t, m in combos)
        + f"   (rank of the expected chunk, - = not in top {TOP_K})"
    )
    with Session(get_engine()) as session:
        for i, question in enumerate(questions):
            row = {**question}
            for text, method in combos:
                chunks = SEARCHES[method](session, question[text], embeddings[text][i])
                found = [chunk_key(chunk) for chunk in chunks]
                row[f"{text}/{method}"] = {
                    "found": found,
                    "rank": first_relevant_rank(found, question["expected"]),
                }
            rows.append(row)
            ranks = [row[f"{t}/{m}"]["rank"] or "-" for t, m in combos]
            print("  ".join(f"{r:>12}" for r in ranks) + f"   {question['query']}")

    print(f"\n{'':12}" + "".join(f"{t[:5] + '/' + m:>14}" for t, m in combos))
    results = {f"{t}/{m}": metrics([row[f"{t}/{m}"]["rank"] for row in rows]) for t, m in combos}
    for name in results["question/vector"]:
        print(f"{name:12}" + "".join(f"{results[combo][name]:14.2f}" for combo in results))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps({"metrics": results, "questions": rows}, ensure_ascii=False, indent=2)
    )


if __name__ == "__main__":
    main()
