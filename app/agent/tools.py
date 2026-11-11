from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from openai import OpenAI
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Conversation, Lead, Meeting
from app.rag.store import search_chunks

TIMEZONE = ZoneInfo("Europe/Madrid")

# Fake calendar settings.
CALENDAR_WEEKDAYS = 10  # how many weekdays ahead (10 = two working weeks)
SLOT_HOURS = (10, 11, 12, 15, 16, 17)  # meeting start times each day
MAX_SLOTS_OFFERED = 6  # how many free slots the model sees at once

# Qualification rules: the model extracts the data, this code decides.
MIN_COMPANY_SIZE = 10
QUALIFYING_TIMELINES = {"now", "1-3 months"}
REQUIRED_LEAD_FIELDS = ("company_size", "use_case", "timeline")

# RAG: how many doc chunks the model gets per search.
SEARCH_RESULTS = 3


@dataclass
class ToolContext:
    """What our code (not the model) gives to every tool."""

    session: Session
    conversation: Conversation
    client: OpenAI  # to embed search queries
    embedding_model: str


def search_docs(ctx: ToolContext, query: str) -> dict:
    chunks = search_chunks(
        ctx.session, ctx.client, ctx.embedding_model, query, SEARCH_RESULTS
    )
    return {
        "results": [
            {"source": chunk.source, "section": chunk.section, "text": chunk.text}
            for chunk in chunks
        ]
    }


def _calendar_slots() -> list[datetime]:
    """Fake calendar: SLOT_HOURS on each of the next CALENDAR_WEEKDAYS weekdays."""
    slots = []
    day = date.today()
    weekdays_added = 0
    while weekdays_added < CALENDAR_WEEKDAYS:
        day += timedelta(days=1)
        if day.weekday() < 5:
            weekdays_added += 1
            for hour in SLOT_HOURS:
                slots.append(datetime.combine(day, time(hour), TIMEZONE))
    return slots


def _free_slots(ctx: ToolContext) -> list[datetime]:
    booked = set(ctx.session.scalars(select(Meeting.start_time)))
    return [slot for slot in _calendar_slots() if slot not in booked]


def _meeting_refusal(lead: Lead | None) -> dict | None:
    """Why this lead can't get a meeting yet, or None if it can."""
    if lead is None or lead.status == "in_progress":
        missing = missing_lead_fields(lead) if lead else list(REQUIRED_LEAD_FIELDS)
        return {
            "error": "Lead not qualified yet. Learn the missing fields first.",
            "missing": missing,
        }
    if lead.status == "not_qualified":
        return {
            "error": (
                "Demos are only for qualified leads: do not offer times or book. "
                "Tell the user honestly, then suggest starting on PostHog's free tier "
                "and, if they are an early-stage startup, the startup program. "
                "Use search_docs for the details."
            )
        }
    return None


def get_available_slots(ctx: ToolContext) -> dict:
    if refusal := _meeting_refusal(ctx.conversation.lead):
        return refusal
    return {"slots": [slot.isoformat() for slot in _free_slots(ctx)[:MAX_SLOTS_OFFERED]]}


def book_meeting(ctx: ToolContext, email: str, slot: str) -> dict:
    if refusal := _meeting_refusal(ctx.conversation.lead):
        return refusal
    if "@" not in email:
        return {"error": "Invalid email. Ask the user for a valid email address."}
    try:
        start_time = datetime.fromisoformat(slot)
    except ValueError:
        return {"error": "Invalid slot format. Use a slot from get_available_slots."}
    if start_time not in _free_slots(ctx):
        return {"error": "Slot not available. Offer the user the available slots."}

    ctx.session.add(
        Meeting(conversation=ctx.conversation, email=email, start_time=start_time)
    )
    return {"status": "booked", "email": email, "slot": slot}


def missing_lead_fields(lead: Lead) -> list[str]:
    return [field for field in REQUIRED_LEAD_FIELDS if getattr(lead, field) is None]


def compute_lead_status(lead: Lead) -> str:
    if missing_lead_fields(lead):
        return "in_progress"
    if lead.company_size >= MIN_COMPANY_SIZE and lead.timeline in QUALIFYING_TIMELINES:
        return "qualified"
    return "not_qualified"


def qualify_lead(
    ctx: ToolContext,
    name: str | None,
    email: str | None,
    company: str | None,
    company_size: int | None,
    use_case: str | None,
    timeline: str | None,
) -> dict:
    if email is not None and "@" not in email:
        return {"error": "Invalid email. Ask the user for a valid email address."}
    if company_size is not None and company_size < 1:
        return {"error": "company_size must be a positive number of employees."}

    lead = ctx.conversation.lead
    if lead is None:
        lead = Lead()
        ctx.conversation.lead = lead

    new_values = {
        "name": name,
        "email": email,
        "company": company,
        "company_size": company_size,
        "use_case": use_case,
        "timeline": timeline,
    }
    for field, value in new_values.items():
        if value is not None:
            setattr(lead, field, value)

    lead.status = compute_lead_status(lead)
    return {"status": lead.status, "missing": missing_lead_fields(lead)}


TOOLS = [
    {
        "type": "function",
        "name": "search_docs",
        "description": (
            "Search the PostHog documentation. Use it before answering any question "
            "about PostHog's products, features, pricing, setup or privacy."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "A short, self-contained search query in English, "
                        "e.g. 'session replay pricing'."
                    ),
                },
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "get_available_slots",
        "description": (
            "Get the available time slots for a demo meeting with the sales team. "
            "Use it when the user wants to schedule a meeting or demo."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "book_meeting",
        "description": (
            "Book a demo meeting in one of the available slots. Only qualified "
            "leads can book (see qualify_lead). Only call it once the user has "
            "chosen a slot and given their email."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "email": {
                    "type": "string",
                    "description": "The user's email address.",
                },
                "slot": {
                    "type": "string",
                    "description": "The chosen slot, exactly as returned by get_available_slots.",
                },
            },
            "required": ["email", "slot"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "qualify_lead",
        "description": (
            "Save what you have learned about the lead and get their qualification "
            "status plus the fields still missing. Call it whenever the user shares "
            "new information about themselves or their company. Pass null for "
            "anything you don't know yet; known values are never erased."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": ["string", "null"], "description": "The user's name."},
                "email": {"type": ["string", "null"], "description": "The user's email."},
                "company": {"type": ["string", "null"], "description": "Company name."},
                "company_size": {
                    "type": ["integer", "null"],
                    "description": "Number of employees at the company.",
                },
                "use_case": {
                    "type": ["string", "null"],
                    "description": "What they want to use the product for, in one sentence.",
                },
                "timeline": {
                    "type": ["string", "null"],
                    "enum": ["now", "1-3 months", "later", None],
                    "description": "When they want to start using the product.",
                },
            },
            "required": ["name", "email", "company", "company_size", "use_case", "timeline"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]

TOOL_FUNCTIONS = {
    "search_docs": search_docs,
    "get_available_slots": get_available_slots,
    "book_meeting": book_meeting,
    "qualify_lead": qualify_lead,
}
