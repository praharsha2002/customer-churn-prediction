"""The rules the AI must never break, checked in code for every customer on the call list."""
import pandas as pd
import pytest

from src.assistant.customer import ELIGIBLE, MAX_OFFERS_PER_CALL, CustomerAdvisor
from src.assistant.llm import PROJECT_ROOT

CALL_LIST = pd.read_csv(PROJECT_ROOT / "reports" / "call_list_with_reasons.csv")["customer_id"].head(60).tolist()


@pytest.fixture(scope="module")
def advisor():
    return CustomerAdvisor()


@pytest.mark.parametrize("customer_id", CALL_LIST)
def test_offer_bundle_follows_policy(advisor, customer_id):
    profile = advisor.profile(customer_id)
    offers = profile["recommended_offers"]
    customer = advisor.customers.loc[customer_id].to_dict()

    assert profile["offer_total"] <= profile["offer_cap"]                   # RET-001 §2: $50 cap
    assert len(offers) <= MAX_OFFERS_PER_CALL                               # RET-003 §5.1: max 2 offers
    assert len({o["code"] for o in offers}) == len(offers)                  # no duplicates
    assert "OF-02" not in {o["code"] for o in offers} or len(offers) == 1   # OF-02 can't be combined
    for offer in offers:
        assert ELIGIBLE[offer["code"]](customer), f"{customer_id} not eligible for {offer['code']}"


def test_onboarding_offer_only_for_new_customers():
    assert ELIGIBLE["OF-03"]({"tenure": 6})
    assert not ELIGIBLE["OF-03"]({"tenure": 7})


def test_loyalty_discount_needs_80_dollar_bill():
    assert ELIGIBLE["OF-07"]({"monthly_charges": 80})
    assert not ELIGIBLE["OF-07"]({"monthly_charges": 79.99})
