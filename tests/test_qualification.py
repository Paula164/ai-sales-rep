from app.agent.tools import compute_lead_status, missing_lead_fields
from app.models import Lead


def test_new_lead_misses_all_required_fields():
    lead = Lead()
    assert missing_lead_fields(lead) == ["company_size", "use_case", "timeline"]


def test_lead_with_missing_fields_is_in_progress():
    lead = Lead(company_size=50, use_case="Product analytics")
    assert compute_lead_status(lead) == "in_progress"


def test_big_company_starting_now_is_qualified():
    lead = Lead(company_size=50, use_case="Product analytics", timeline="now")
    assert compute_lead_status(lead) == "qualified"


def test_big_company_starting_soon_is_qualified():
    lead = Lead(company_size=50, use_case="Product analytics", timeline="1-3 months")
    assert compute_lead_status(lead) == "qualified"


def test_small_company_is_not_qualified():
    lead = Lead(company_size=3, use_case="Side project", timeline="now")
    assert compute_lead_status(lead) == "not_qualified"


def test_company_without_urgency_is_not_qualified():
    lead = Lead(company_size=50, use_case="Product analytics", timeline="later")
    assert compute_lead_status(lead) == "not_qualified"


def test_exactly_minimum_size_is_qualified():
    lead = Lead(company_size=10, use_case="Product analytics", timeline="now")
    assert compute_lead_status(lead) == "qualified"
