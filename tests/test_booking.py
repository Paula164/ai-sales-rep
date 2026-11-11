from sqlalchemy import func, select

from app.agent.tools import _calendar_slots
from app.models import Lead, Meeting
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


def count_meetings(db) -> int:
    return db.scalar(select(func.count()).select_from(Meeting))


def test_qualified_lead_can_book(client, fake_openai, db):
    slot = _calendar_slots()[0].isoformat()
    fake_openai.script(
        [tool_call("qualify_lead", **lead_data())],
        [tool_call("book_meeting", email="paula@acme.com", slot=slot)],
        "¡Reunión reservada!",
    )

    client.post("/chat", json={"message": "Quiero una demo"})

    assert fake_openai.last_tool_results()[-1]["status"] == "booked"
    assert count_meetings(db) == 1


def test_unqualified_lead_cannot_book(client, fake_openai, db):
    slot = _calendar_slots()[0].isoformat()
    fake_openai.script(
        [tool_call("qualify_lead", **lead_data(company_size=3))],
        [tool_call("book_meeting", email="paula@acme.com", slot=slot)],
        "Lo siento, las demos son para equipos más grandes.",
    )

    client.post("/chat", json={"message": "Quiero una demo"})

    assert "error" in fake_openai.last_tool_results()[-1]
    assert count_meetings(db) == 0


def test_qualified_lead_sees_slots(client, fake_openai):
    fake_openai.script(
        [tool_call("qualify_lead", **lead_data())],
        [tool_call("get_available_slots")],
        "Estos son los huecos libres.",
    )

    client.post("/chat", json={"message": "Quiero una demo"})

    assert len(fake_openai.last_tool_results()[-1]["slots"]) > 0


def test_unqualified_lead_sees_no_slots(client, fake_openai):
    fake_openai.script(
        [tool_call("qualify_lead", **lead_data(company_size=3))],
        [tool_call("get_available_slots")],
        "Las demos son para equipos más grandes, pero puedes empezar gratis.",
    )

    client.post("/chat", json={"message": "Quiero una demo"})

    result = fake_openai.last_tool_results()[-1]
    assert "slots" not in result
    assert "free tier" in result["error"]


def test_qualify_lead_keeps_known_values(client, fake_openai, db):
    nothing_known = {field: None for field in lead_data()}
    fake_openai.script(
        [tool_call("qualify_lead", **(nothing_known | {"company": "Acme"}))],
        "¿Cuántas personas sois?",
        [tool_call("qualify_lead", **(nothing_known | {"company_size": 50}))],
        "¡Genial!",
    )
    first = client.post("/chat", json={"message": "Soy de Acme"}).json()

    client.post(
        "/chat",
        json={"message": "Somos 50", "conversation_id": first["conversation_id"]},
    )

    lead = db.scalars(select(Lead)).one()
    assert lead.company == "Acme"
    assert lead.company_size == 50
