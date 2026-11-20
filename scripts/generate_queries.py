"""Ask Luna for the search_docs query of each question in evals/retrieval_questions.json.

Run it with: uv run python -m scripts.generate_queries
(`-m` runs it from the project root, so `import app...` works.)
Luna's queries change between runs, so it generates BATCHES batches and saves them all in
evals/luna_queries.json, which eval_retrieval.py reads. The file is kept in git so results
can be reproduced; regenerate it only when the prompt or the tool description changes.
"""

import json
from datetime import date
from pathlib import Path

from openai import OpenAI

from app.agent.agent import SYSTEM_PROMPT
from app.agent.tools import TOOLS
from app.config import get_settings

QUESTIONS = Path("evals/retrieval_questions.json")
OUTPUT = Path("evals/luna_queries.json")
BATCHES = 3  # Luna's queries vary between runs: several batches show the noise


def main() -> None:
    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key.get_secret_value())
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    unique_questions = list(dict.fromkeys([q["question"] for q in questions]))
    batches = []
    for i in range(BATCHES):
        print(f"Batch {i + 1}/{BATCHES}")
        queries = []
        for question in unique_questions:
            response = client.responses.create(
                model=settings.agent_model,
                instructions=SYSTEM_PROMPT,
                input=question,
                tool_choice={"type": "function", "name": "search_docs"},
                tools=TOOLS,
            )
            tool_calls = [item for item in response.output if item.type == "function_call"]
            if len(tool_calls) != 1:
                raise RuntimeError(
                    f"Expected 1 search_docs call, got {len(tool_calls)}: {question}"
                )
            [call] = tool_calls
            arguments = json.loads(call.arguments)
            query = arguments["query"]
            print(f"Question: {question}\nQuery: {query}\n")
            queries.append(
                {
                    "question": question,
                    "query": query,
                }
            )
        batches.append(queries)

    OUTPUT.write_text(
        json.dumps(
            {
                "model": settings.agent_model,
                "generated": date.today().isoformat(),
                "batches": batches,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
