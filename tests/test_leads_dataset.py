import json
from pathlib import Path

import pytest

from app.agent.tools import compute_lead_status
from app.models import Lead

LEADS = json.loads(Path("evals/leads.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("lead", LEADS, ids=[lead["id"] for lead in LEADS])
def test_expected_status_matches_rules(lead):
    assert compute_lead_status(Lead(**lead["profile"])) == lead["expected_status"]


def test_dataset_covers_every_status():
    statuses = {lead["expected_status"] for lead in LEADS}
    assert statuses == {"qualified", "not_qualified", "in_progress"}
