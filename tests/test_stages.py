import pytest

from app.agent.stages import STAGE_PROMPTS, STAGE_TOOLS, choose_stage, next_stage
from app.agent.tools import TOOL_FUNCTIONS


def test_first_message_goes_to_greeting():
    history = []
    status = None
    assert choose_stage(history, status) == "greeting"


def test_no_lead_yet_goes_to_qualification():
    history = [{"role": "user", "content": "Hello"}]
    status = None
    assert choose_stage(history, status) == "qualification"


def test_lead_in_progress_goes_to_qualification():
    history = [{"role": "user", "content": "Hello"}]
    status = "in_progress"
    assert choose_stage(history, status) == "qualification"


def test_qualified_lead_goes_to_proposal():
    history = [{"role": "user", "content": "Hello"}]
    status = "qualified"
    assert choose_stage(history, status) == "proposal"


def test_not_qualified_lead_goes_to_free_tier():
    history = [{"role": "user", "content": "Hello"}]
    status = "not_qualified"
    assert choose_stage(history, status) == "free_tier"


def test_unknown_status_raises():
    history = [{"role": "user", "content": "Hello"}]
    status = "unknown"
    with pytest.raises(ValueError):
        choose_stage(history, status)


def test_every_stage_tool_exists():
    stages = ["greeting", "qualification", "proposal", "free_tier"]
    for stage in stages:
        assert STAGE_TOOLS[stage] <= set(TOOL_FUNCTIONS), f"stage {stage} has an unknown tool"


def test_stages_present_in_stage_tools_and_stage_prompts():
    stages = {"greeting", "qualification", "proposal", "free_tier"}

    assert stages == set(STAGE_TOOLS), "STAGE_TOOLS doesn't match the stages"
    assert stages == set(STAGE_PROMPTS), "STAGE_PROMPTS doesn't match the stages"


@pytest.mark.parametrize(
    ("stage", "status", "expected"),
    [
        ("greeting", "qualified", "proposal"),
        ("greeting", "in_progress", None),
        ("qualification", "in_progress", None),
        ("proposal", "not_qualified", "free_tier"),
        ("proposal", "qualified", None),
        ("qualification", "qualified", "proposal"),
        ("qualification", "not_qualified", "free_tier"),
        ("free_tier", "qualified", "proposal"),
        ("free_tier", "not_qualified", None),
        ("greeting", None, None),
    ],
)
def test_next_stage(stage, status, expected):
    assert next_stage(stage, status) == expected
