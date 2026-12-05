from dataclasses import dataclass
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from openai import OpenAI

from app.agent.agent import run_agent
from app.agent.stages import choose_stage, next_stage
from app.agent.tools import ToolContext


class SalesInput(TypedDict):  # the admission sheet: what the turn starts with
    messages: list[dict]
    status: str | None


class SalesState(SalesInput):  # the full form = the admission sheet + what desks fill in
    stage: str
    reply: str


@dataclass
class SalesContext:
    client: OpenAI
    model: str
    tool_ctx: ToolContext  # what our code gives to every tool, including search_docs


def run_stage(stage: str, state: SalesState, runtime: Runtime[SalesContext]) -> dict:
    """Run one stage of the turn and return the state fields it changes."""
    ctx = runtime.context
    reply = run_agent(ctx.client, ctx.model, state["messages"], stage, ctx.tool_ctx)
    lead = ctx.tool_ctx.conversation.lead
    status = lead.status if lead else None
    return {
        "reply": reply,
        "stage": stage,
        "status": status,
    }


def greeting(state: SalesState, runtime: Runtime[SalesContext]) -> dict:
    return run_stage("greeting", state, runtime)


def qualification(state: SalesState, runtime: Runtime[SalesContext]) -> dict:
    return run_stage("qualification", state, runtime)


def proposal(state: SalesState, runtime: Runtime[SalesContext]) -> dict:
    return run_stage("proposal", state, runtime)


def free_tier(state: SalesState, runtime: Runtime[SalesContext]) -> dict:
    return run_stage("free_tier", state, runtime)


def route_start(state: SalesState) -> str:
    """Router at the start of the turn: the first stage that answers."""
    return choose_stage(state["messages"][:-1], state["status"])


def route_next(state: SalesState) -> str:
    """Router after each stage: another stage, or END to finish the turn."""
    return next_stage(state["stage"], state["status"]) or END


builder = StateGraph(SalesState, input_schema=SalesInput, context_schema=SalesContext)
builder.add_node("greeting", greeting)
builder.add_node("qualification", qualification)
builder.add_node("proposal", proposal)
builder.add_node("free_tier", free_tier)
builder.add_conditional_edges(
    START, route_start, ["greeting", "qualification", "proposal", "free_tier"]
)
builder.add_conditional_edges("greeting", route_next, ["proposal", "free_tier", END])
builder.add_conditional_edges("qualification", route_next, ["proposal", "free_tier", END])
builder.add_conditional_edges("proposal", route_next, ["free_tier", END])
builder.add_conditional_edges("free_tier", route_next, ["proposal", END])
sales_graph = builder.compile()
