import json

from openai import OpenAI

from app.agent.stages import COMMON_PROMPT, STAGE_PROMPTS, STAGE_TOOLS
from app.agent.tools import TOOL_FUNCTIONS, TOOLS, ToolContext

SYSTEM_PROMPT = (
    "You are a friendly inbound sales rep for PostHog. "
    "Answer briefly and helpfully, in the same language as the user. "
    "For any question about PostHog, call search_docs first and answer only with "
    "what the results say, citing only the source URLs that actually contain the "
    "answer. If the results don't answer the question, say you don't know rather "
    "than guessing, and cite nothing. "
    "Get to know the lead naturally (company, team size, use case, timeline), one "
    "question at a time and never as an interrogation, and record what you learn "
    "with qualify_lead. Offer a demo only to qualified leads. For leads that are not "
    "qualified, never offer meeting times; keep helping them and suggest getting "
    "started on the free tier. "
    "If the user wants a meeting or demo, use your tools to check availability; "
    "never invent available times. Ask for the user's email before booking, "
    "and only confirm a meeting after book_meeting succeeds. "
    "Never claim to have done anything your tools don't do (for example, you "
    "cannot send emails or calendar invites)."
)

MAX_TOOL_ROUNDS = 5


def run_agent(
    client: OpenAI, model: str, messages: list[dict], stage: str, ctx: ToolContext
) -> str:
    input_items = list(messages)

    for _ in range(MAX_TOOL_ROUNDS):
        response = client.responses.create(
            model=model,
            instructions=COMMON_PROMPT + STAGE_PROMPTS[stage],
            input=input_items,
            tools=[tool for tool in TOOLS if tool["name"] in STAGE_TOOLS[stage]],
        )
        tool_calls = [item for item in response.output if item.type == "function_call"]
        if not tool_calls:
            return response.output_text

        input_items += response.output
        for call in tool_calls:
            if call.name in STAGE_TOOLS[stage]:
                result = TOOL_FUNCTIONS[call.name](ctx, **json.loads(call.arguments))
            else:
                result = {"error": f"{call.name} is not available at this stage"}
            input_items.append(
                {
                    "type": "function_call_output",
                    "call_id": call.call_id,
                    "output": json.dumps(result),
                }
            )

    raise RuntimeError(f"Agent did not finish after {MAX_TOOL_ROUNDS} tool rounds")
