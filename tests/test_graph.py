from app.agent.graph import SalesContext, sales_graph
from app.agent.tools import ToolContext
from app.models import Conversation, Lead
from tests.fakes import tool_call


def lead_data(**changes) -> dict:
    """Arguments for qualify_lead: a qualified lead, unless `changes` says otherwise."""
    data = {
        "name": "Paula",
        "email": "paula@acme.com",
        "company": "Acme",
        "company_size": 50,
        "use_case": "Product analytics",
        "timeline": "now",
    }
    return data | changes


def make_context(db, fake_openai) -> SalesContext:
    """The equipment for one graph run: the fake model and a new conversation."""
    tool_ctx = ToolContext(
        session=db,
        conversation=Conversation(),
        client=fake_openai,
        embedding_model="test-embedding",
    )
    return SalesContext(client=fake_openai, model="test-model", tool_ctx=tool_ctx)


def test_lead_qualified_in_greeting(fake_openai, db):
    fake_openai.script(
        [tool_call("qualify_lead", **lead_data())],  # tape step 1: "run qualify_lead"
        "A",  # tape step 2: answer "A"
        "B",  # tape step 3: answer "B"
    )

    final = sales_graph.invoke(
        {
            "messages": [{"role": "user", "content": "Hola, somos 50 y quiero demo ya"}],
            "status": None,
        },  # the initial form
        context=make_context(db, fake_openai),  # the equipment
        config={"recursion_limit": 10},  # safety net against loops
    )

    assert final["status"] == "qualified"
    assert final["stage"] == "proposal"
    assert final["reply"] == "B"
    assert "get_available_slots" in [tool["name"] for tool in fake_openai.requests[2]["tools"]]
    assert len(fake_openai.requests) == 3  # two stages: qualification (tool + A), proposal (B)


def test_no_timeline_in_greeting(fake_openai, db):
    fake_openai.script(
        [tool_call("qualify_lead", **lead_data(timeline=None))],  # tape step 1: "run qualify_lead"
        "A",  # tape step 2: answer "A"
    )

    final = sales_graph.invoke(
        {
            "messages": [{"role": "user", "content": "Hola, somos 50"}],
            "status": None,
        },  # the initial form
        context=make_context(db, fake_openai),  # the equipment
        config={"recursion_limit": 10},  # safety net against loops
    )

    assert final["status"] == "in_progress"
    assert final["stage"] == "greeting"
    assert final["reply"] == "A"
    assert len(fake_openai.requests) == 2  # one stage: tool call + answer


def test_small_company_in_greeting(fake_openai, db):
    fake_openai.script(
        [tool_call("qualify_lead", **lead_data(company_size=3))],  # tape step 1: "run qualify_lead"
        "A",  # tape step 2: answer "A"
        "B",  # tape step 3: answer "B"
    )

    final = sales_graph.invoke(
        {
            "messages": [{"role": "user", "content": "Hola, somos 3 y quiero demo ya"}],
            "status": None,
        },  # the initial form
        context=make_context(db, fake_openai),  # the equipment
        config={"recursion_limit": 10},  # safety net against loops
    )

    assert final["status"] == "not_qualified"
    assert final["stage"] == "free_tier"
    assert final["reply"] == "B"
    assert "get_available_slots" not in [tool["name"] for tool in fake_openai.requests[2]["tools"]]
    assert len(fake_openai.requests) == 3  # two stages: greeting (tool + A), free_tier (B)


def test_second_turn_enters_qualification_and_moves_to_proposal(fake_openai, db):
    fake_openai.script(
        [
            tool_call(
                "qualify_lead",
                name=None,
                email=None,
                company=None,
                company_size=None,
                use_case=None,
                timeline="now",
            )  # only the new data: the rest is already in the lead
        ],
        "A",  # tape step 2: answer "A"
        "B",  # tape step 3: answer "B"
    )

    context = make_context(db, fake_openai)
    context.tool_ctx.conversation.lead = Lead(
        company_size=50, use_case="Product analytics", status="in_progress"
    )

    final = sales_graph.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": "Hola, somos 50 y queremos analítica de producto",
                },  # turn 1
                {
                    "role": "assistant",
                    "content": "¡Genial! ¿Cuándo queréis empezar?",
                },  # turn 1 (written by hand, not on the tape)
                {"role": "user", "content": "Ahora mismo"},  # turn 2: the new message
            ],
            "status": "in_progress",
        },  # the initial form
        context=context,  # the equipment
        config={"recursion_limit": 10},  # safety net against loops
    )

    assert final["status"] == "qualified"
    assert final["stage"] == "proposal"
    assert final["reply"] == "B"
    assert len(fake_openai.requests) == 3  # two stages: qualification (tool + A), proposal (B)
    assert "get_available_slots" in [tool["name"] for tool in fake_openai.requests[-1]["tools"]]
