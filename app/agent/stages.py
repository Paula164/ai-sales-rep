def choose_stage(history: list[dict], status: str | None) -> str:
    """Which stage handles this turn: "greeting", "qualification", "proposal" or "free_tier".

    `history` is the conversation before the new message; `status` is the lead's status,
    or None if no lead has been recorded yet. Code decides the stage, not the model.
    """

    if not history:
        return "greeting"
    if status is None or status == "in_progress":
        return "qualification"
    if status == "qualified":
        return "proposal"
    if status == "not_qualified":
        return "free_tier"
    raise ValueError(f"Unknown lead status: {status}")
