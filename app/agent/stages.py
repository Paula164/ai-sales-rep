DECISION_STAGES = {"proposal", "free_tier"}  # stages worth switching to within a turn


def choose_stage(history: list[dict], status: str | None) -> str:
    """Which stage handles this turn: "greeting", "qualification", "proposal" or "free_tier".

    `history` is the conversation before the new message; `status` is the lead's status,
    or None if no lead has been recorded yet. Code decides the stage, not the model.
    """

    if not history:
        return "greeting"
    return stage_for_status(status)


def stage_for_status(status: str | None) -> str:
    """The stage that handles a lead with this status (once the conversation has started)."""
    if status is None or status == "in_progress":
        return "qualification"
    if status == "qualified":
        return "proposal"
    if status == "not_qualified":
        return "free_tier"
    raise ValueError(f"Unknown lead status: {status}")


def next_stage(stage: str, status: str | None) -> str | None:
    """Where to go after `stage` has answered: another stage, or None to end the turn.

    Only switch when the decision changed (the lead became qualified or not qualified)
    and another stage handles that; the lead can't add anything new within a turn.
    """
    target = stage_for_status(status)  # normalize to the stage that handles this status

    if stage != target and target in DECISION_STAGES:
        return target
    return None


COMMON_PROMPT = (
    "You are a friendly inbound sales rep for PostHog. "
    "Answer briefly and helpfully, in the same language as the user. "
    "For any question about PostHog, call search_docs first and answer only with "
    "what the results say, citing only the source URLs that actually contain the "
    "answer. If the results don't answer the question, say you don't know rather "
    "than guessing, and cite nothing. Never claim to have done anything your "
    "tools don't do (for example, you cannot send emails or calendar invites). "
)

STAGE_PROMPTS = {
    "greeting": (
        "Welcome the lead, answer their question if they asked one, and start learning "
        "what's needed to qualify them; record anything they share with qualify_lead. "
    ),
    "qualification": (
        "Get to know the lead naturally (company, team size, use case, timeline), "
        "one question at a time and never as an interrogation, "
        "and record what you learn with qualify_lead. "
    ),
    "proposal": (
        "The lead is qualified: offer a demo. If the user wants a meeting or demo, "
        "use your tools to check availability; never invent available times. "
        "Ask for the user's email before booking, and only confirm a meeting after "
        "book_meeting succeeds. "
    ),
    "free_tier": (
        "This lead is not qualified yet. Never offer meeting times; keep helping them "
        "and suggest getting started on the free tier. "
    ),
}

STAGE_TOOLS = {
    "greeting": {"search_docs", "qualify_lead"},
    "qualification": {"search_docs", "qualify_lead"},
    "proposal": {"search_docs", "qualify_lead", "get_available_slots", "book_meeting"},
    "free_tier": {"search_docs", "qualify_lead"},
}
