"""Run the same conversations (evals/scenarios.json) with several models and save the results.

Run it with: uv run python -m scripts.compare_models gpt-5-mini gpt-6-luna
Nothing is saved in the database: every scenario is rolled back at the end.
"""

import json
import sys
import time
from datetime import datetime
from pathlib import Path

from openai import OpenAI, OpenAIError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agent.agent import run_agent
from app.agent.stages import choose_stage
from app.agent.tools import ToolContext
from app.config import get_settings
from app.db import get_engine
from app.models import Conversation, Meeting

SCENARIOS = json.loads(Path("evals/scenarios.json").read_text(encoding="utf-8"))
OUTPUT = Path("evals/results/model_comparison.json")

# USD per 1M tokens (input, output), from OpenAI's model pages. Ignores cache discounts.
PRICES = {"gpt-5-mini": (0.25, 2.00), "gpt-6-luna": (0.10, 0.50)}


LEAD_FIELDS = ("name", "email", "company", "company_size", "use_case", "timeline")


class RecordingClient:
    """Wraps the real OpenAI client and writes down every model call: tools, results, tokens."""

    def __init__(self, client: OpenAI):
        self.responses = self  # run_agent calls client.responses.create(...)
        self.embeddings = client.embeddings  # search_docs uses the real one
        self._client = client
        self.tool_calls = []
        self.input_tokens = 0
        self.output_tokens = 0

    def create(self, **kwargs):
        # Tool results travel in the *next* request, so we pick them up from its input.
        results = {
            item["call_id"]: json.loads(item["output"])
            for item in kwargs["input"]
            if isinstance(item, dict) and item.get("type") == "function_call_output"
        }
        for call in self.tool_calls:
            call["result"] = results.get(call["call_id"], call.get("result"))

        response = self._client.responses.create(**kwargs)
        self.input_tokens += response.usage.input_tokens
        self.output_tokens += response.usage.output_tokens
        for item in response.output:
            if item.type == "function_call":
                self.tool_calls.append(
                    {
                        "call_id": item.call_id,
                        "name": item.name,
                        "arguments": json.loads(item.arguments),
                        "result": None,
                    }
                )
        return response


def run_scenario(client: OpenAI, model: str, session: Session, scenario: dict) -> dict:
    settings = get_settings()
    conversation = Conversation()
    session.add(conversation)
    history, turns = [], []

    for message in scenario["messages"]:
        recorder = RecordingClient(client)
        ctx = ToolContext(session, conversation, recorder, settings.embedding_model)
        status = conversation.lead.status if conversation.lead else None
        stage = choose_stage(history, status)
        start = time.perf_counter()
        try:
            reply = run_agent(
                recorder, model, history + [{"role": "user", "content": message}], stage, ctx
            )
        except (OpenAIError, RuntimeError) as error:
            # a failing model is a result too; our own bugs (TypeError...) still stop the script
            reply = f"ERROR: {type(error).__name__}: {error}"
        history += [{"role": "user", "content": message}, {"role": "assistant", "content": reply}]
        turns.append(
            {
                "user": message,
                "reply": reply,
                "seconds": round(time.perf_counter() - start, 2),
                "tool_calls": recorder.tool_calls,
                "input_tokens": recorder.input_tokens,
                "output_tokens": recorder.output_tokens,
            }
        )

    meetings = session.scalar(
        select(func.count()).select_from(Meeting).where(Meeting.conversation == conversation)
    )
    lead = conversation.lead
    result = {
        "id": scenario["id"],
        "turns": turns,
        "lead_status": lead.status if lead else None,
        "lead_profile": {field: getattr(lead, field) for field in LEAD_FIELDS} if lead else None,
        "meetings": meetings,
    }
    session.rollback()  # leave the database exactly as it was
    return result


def _same(found, expected) -> bool:
    """Equal, ignoring case and spaces for text ("Acme " == "acme")."""
    if isinstance(found, str) and isinstance(expected, str):
        return found.strip().casefold() == expected.strip().casefold()
    return found == expected


def check(scenario: dict, result: dict) -> dict:
    """Compare the result with what the scenario expects. True = passed."""
    expect = scenario["expect"]
    calls = [call for turn in result["turns"] for call in turn["tool_calls"]]
    checks = {"no_errors": not any(turn["reply"].startswith("ERROR") for turn in result["turns"])}
    # Tool calling accuracy
    if "uses_search_docs" in expect:
        used = any(call["name"] == "search_docs" for call in calls)
        checks["uses_search_docs"] = used == expect["uses_search_docs"]
    if "book_meeting_email" in expect:
        checks["book_meeting_email"] = any(
            call["name"] == "book_meeting"
            and _same(call["arguments"]["email"], expect["book_meeting_email"])
            for call in calls
        )
    # Qualification accuracy: one check per expected field
    if "lead_status" in expect:
        checks["lead_status"] = result["lead_status"] == expect["lead_status"]
    for field, expected in expect.get("profile", {}).items():
        found = (result["lead_profile"] or {}).get(field)
        checks[f"profile.{field}"] = _same(found, expected)
    # Booking compliance (what really happened in the database)
    if "meetings" in expect:
        checks["meetings"] = result["meetings"] == expect["meetings"]
    return checks


def main(models: list[str]) -> None:
    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key.get_secret_value())
    results = {"created_at": datetime.now().isoformat(timespec="seconds"), "models": {}}

    with Session(get_engine()) as session:
        for model in models:
            print(f"\n== {model}")
            scenario_results = []
            for scenario in SCENARIOS:
                result = run_scenario(client, model, session, scenario)
                result["checks"] = check(scenario, result)
                scenario_results.append(result)
                failed = [name for name, passed in result["checks"].items() if not passed]
                print(f"  {'FAIL' if failed else 'OK  '} {scenario['id']}  {failed or ''}")
            results["models"][model] = scenario_results

    results["scenarios"] = SCENARIOS
    results["prices"] = PRICES
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {OUTPUT}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["gpt-5-mini", "gpt-6-luna"])
