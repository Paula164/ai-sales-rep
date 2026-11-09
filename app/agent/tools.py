from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Conversation, Meeting

TIMEZONE = ZoneInfo("Europe/Madrid")


@dataclass
class ToolContext:
    """What our code (not the model) gives to every tool."""

    session: Session
    conversation: Conversation


def _calendar_slots() -> list[datetime]:
    """Fake calendar: 10:00 and 16:00 on the next 3 weekdays."""
    slots = []
    day = date.today()
    while len(slots) < 6:
        day += timedelta(days=1)
        if day.weekday() < 5:
            for hour in (10, 16):
                slots.append(datetime.combine(day, time(hour), TIMEZONE))
    return slots


def _free_slots(ctx: ToolContext) -> list[datetime]:
    booked = set(ctx.session.scalars(select(Meeting.start_time)))
    return [slot for slot in _calendar_slots() if slot not in booked]


def get_available_slots(ctx: ToolContext) -> list[str]:
    return [slot.isoformat() for slot in _free_slots(ctx)]


def book_meeting(ctx: ToolContext, email: str, slot: str) -> dict[str, str]:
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


TOOLS = [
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
            "Book a demo meeting in one of the available slots. "
            "Only call it once the user has chosen a slot and given their email."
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
]

TOOL_FUNCTIONS = {
    "get_available_slots": get_available_slots,
    "book_meeting": book_meeting,
}
