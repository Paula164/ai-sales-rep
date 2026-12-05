from app.agent.graph import SalesContext, sales_graph
from app.agent.tools import ToolContext
from app.models import Conversation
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
