import json

from openai import OpenAI

from app.agent.tools import TOOL_FUNCTIONS, TOOLS, ToolContext

SYSTEM_PROMPT = (
    "You are a friendly inbound sales rep for a software product. "
    "Answer briefly and helpfully, in the same language as the user. "
    "If the user wants a meeting or demo, use your tools to check availability; "
    "never invent available times. Ask for the user's email before booking, "
    "and only confirm a meeting after book_meeting succeeds."
)

MAX_TOOL_ROUNDS = 5


def run_agent(
    client: OpenAI, model: str, messages: list[dict], ctx: ToolContext
) -> str:
    input_items = list(messages)

    for _ in range(MAX_TOOL_ROUNDS):
        response = client.responses.create(
            model=model,
            instructions=SYSTEM_PROMPT,
            input=input_items,
            tools=TOOLS,
        )
        tool_calls = [item for item in response.output if item.type == "function_call"]
        if not tool_calls:
            return response.output_text

        input_items += response.output
        for call in tool_calls:
            result = TOOL_FUNCTIONS[call.name](ctx, **json.loads(call.arguments))
            input_items.append(
                {
                    "type": "function_call_output",
                    "call_id": call.call_id,
                    "output": json.dumps(result),
                }
            )

    raise RuntimeError(f"Agent did not finish after {MAX_TOOL_ROUNDS} tool rounds")
