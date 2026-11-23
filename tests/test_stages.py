import pytest

from app.agent.stages import choose_stage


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
