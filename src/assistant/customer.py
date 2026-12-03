"""Everything the assistant knows about one customer: risk, reasons and policy-safe offers.

The rules (who is eligible, the $50 cap, at most 2 offers) are applied here in code,
so the AI never decides which offers are allowed.
"""
import json
import re

import joblib
import numpy as np
import pandas as pd
import shap

from src.assistant.llm import PROJECT_ROOT

REASON_TEXT = {
    "contract": "On a month-to-month contract",
    "tenure": "New customer (short tenure)",
    "internet_service": "Fiber optic plan",
    "monthly_charges": "High monthly bill",
    "payment_method": "Pays by electronic check",
    "tech_support": "No tech support",
    "online_security": "No online security",
}

# Who may receive each offer (RET-001 §3, "Conditions" column)
ELIGIBLE = {
    "OF-01": lambda c: c["contract"] == "Month-to-month",
    "OF-02": lambda c: c["contract"] == "Month-to-month",
    "OF-03": lambda c: c["tenure"] <= 6,
    "OF-04": lambda c: c["tech_support"] == "No",
    "OF-05": lambda c: c["online_security"] == "No",
    "OF-06": lambda c: c["payment_method"] == "Electronic check",
    "OF-07": lambda c: c["monthly_charges"] >= 80,
    "OF-08": lambda c: c["internet_service"] == "Fiber optic",
}
MAX_OFFERS_PER_CALL = 2          # RET-003 §5.1
NOT_COMBINABLE = {"OF-02"}       # RET-001 §3


def read_offer_catalogue():
    """Read offer names, costs and the reason-to-offer table straight from RET-001."""
    text = next((PROJECT_ROOT / "policies").glob("RET-001_*.md")).read_text(encoding="utf-8")
    offers = {}
    for code, name, gets, cost, conditions in re.findall(
            r"^\| (OF-\d+) \| (.+?) \| (.+?) \| \$(\d+) \| (.+?) \|$", text, re.MULTILINE):
        offers[code] = {"code": code, "name": name, "customer_gets": gets,
                        "cost": int(cost), "conditions": conditions}
    reason_map = {reason: [first, alt] for reason, first, alt in re.findall(
        r"^\| (.+?) \| (OF-\d+) \| (OF-\d+|None) \|$", text, re.MULTILINE)}
    return offers, reason_map


class CustomerAdvisor:
    def __init__(self):
        self.policy = json.loads((PROJECT_ROOT / "models" / "targeting_policy.json").read_text())
        self.model = joblib.load(PROJECT_ROOT / "models" / "churn_model.joblib")
        df = pd.read_csv(PROJECT_ROOT / "data" / "processed" / "telco_clean.csv")
        self.customers = df.set_index("customer_id")
        self.features = df.drop(columns=["customer_id", "churn", "churn_flag", "total_charges"]).columns
        self.prep = self.model.named_steps["prep"]
        self.explainer = shap.TreeExplainer(self.model.named_steps["model"])
        self.offers, self.reason_map = read_offer_catalogue()

    def risk_reasons(self, row):
        """Top 3 reasons that push this customer's risk up (SHAP, grouped as in CW-6)."""
        encoded = self.prep.transform(row)
        if hasattr(encoded, "toarray"):
            encoded = encoded.toarray()
        values = np.ravel(self.explainer.shap_values(encoded))
        names = [n.split("__", 1)[1] for n in self.prep.get_feature_names_out()]
        totals = {}
        for name, value in zip(names, values):
            feature = next(f for f in self.features if name == f or name.startswith(f + "_"))
            totals[feature] = totals.get(feature, 0) + value
        ranked = sorted(((v, f) for f, v in totals.items() if v > 0 and f in REASON_TEXT), reverse=True)
        return [{"feature": f, "reason": REASON_TEXT[f], "shap": round(float(v), 3)} for v, f in ranked[:3]]

    def choose_offers(self, customer, reasons):
        """Pick up to 2 eligible offers that match the reasons and fit the $50 cap."""
        cap = self.policy["offer_cost"]
        chosen, total = [], 0
        for reason in reasons:
            for code in self.reason_map.get(reason["reason"], []):
                if code == "None" or code in chosen or code in NOT_COMBINABLE:
                    continue
                cost = self.offers[code]["cost"]
                if ELIGIBLE[code](customer) and total + cost <= cap:
                    chosen.append(code)
                    total += cost
                    break
            if len(chosen) == MAX_OFFERS_PER_CALL:
                break
        return [self.offers[c] for c in chosen], total

    def profile(self, customer_id):
        if customer_id not in self.customers.index:
            raise KeyError(f"Customer {customer_id} not found")
        row = self.customers.loc[[customer_id], self.features]
        customer = row.iloc[0].to_dict()
        score = float(self.model.predict_proba(row)[:, 1][0])
        p = self.policy
        expected_profit = score * p["save_rate"] * customer["monthly_charges"] * p["months_kept"] - p["offer_cost"]
        reasons = self.risk_reasons(row)
        offers, total = self.choose_offers(customer, reasons)
        return {
            "customer_id": customer_id,
            "tenure_months": int(customer["tenure"]),
            "contract": customer["contract"],
            "monthly_charges": float(customer["monthly_charges"]),
            "churn_score": round(score, 3),
            "expected_profit": round(expected_profit, 2),
            "worth_calling": expected_profit > p["contact_if_expected_profit_above"],
            "reasons": reasons,
            "recommended_offers": offers,
            "offer_total": total,
            "offer_cap": p["offer_cost"],
        }
