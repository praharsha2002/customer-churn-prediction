"""Draft a call script for an agent, then check it against policy before anyone sees it."""
import json
import re

from src.assistant import llm

FORBIDDEN = ["predicted", "churn score", "risk score", "likely to leave", "at risk", "our model",
             "algorithm", "machine learning", "AI", "artificial intelligence"]

SYSTEM_PROMPT = """You write short call scripts for ConnectWave retention agents.

Follow the call guidelines exactly:
- Open by saying you are checking in on the customer's service and making sure they are on the best option.
- NEVER tell the customer they were predicted to leave, and never mention any score, model, algorithm or AI.
- Offer ONLY the offers listed in the customer profile, with their exact amounts and conditions. Never invent discounts.
- Ask a question that matches each risk reason.
- Keep the script under 120 words.

End with one line in exactly this format: OFFERS USED: <offer codes separated by commas>"""


def build_prompt(profile):
    facts = {
        "tenure_months": profile["tenure_months"],
        "contract": profile["contract"],
        "monthly_charges": profile["monthly_charges"],
        "risk_reasons": [r["reason"] for r in profile["reasons"]],
        "allowed_offers": [{k: o[k] for k in ("code", "name", "customer_gets", "conditions")}
                           for o in profile["recommended_offers"]],
    }
    return "Customer profile:\n" + json.dumps(facts, indent=2) + "\n\nWrite the agent's call script."


def check_draft(text, profile):
    """Return a list of policy problems found in a draft. Empty list = passed."""
    problems = []
    for phrase in FORBIDDEN:
        if re.search(rf"\b{re.escape(phrase)}\b", text, re.IGNORECASE):
            problems.append(f"forbidden phrase: '{phrase}'")
    allowed = {o["code"] for o in profile["recommended_offers"]}
    match = re.search(r"OFFERS USED:\s*(.*)", text)
    used = set(re.findall(r"OF-\d+", match.group(1))) if match else set()
    if not match:
        problems.append("missing 'OFFERS USED' line")
    if used - allowed:
        problems.append(f"offers not allowed for this customer: {sorted(used - allowed)}")
    if allowed - used:
        problems.append(f"recommended offers not used: {sorted(allowed - used)}")
    mentioned = set(re.findall(r"OF-\d+", text))
    if mentioned - allowed:
        problems.append(f"script mentions other offers: {sorted(mentioned - allowed)}")
    script = text[:match.start()] if match else text
    if len(script.split()) > 130:
        problems.append(f"script too long ({len(script.split())} words)")
    return problems


def draft_offer(profile, max_attempts=2):
    """Ask Claude for a script; if it breaks a rule, ask again once with the problems listed."""
    prompt = build_prompt(profile)
    tokens = {"input": 0, "output": 0}
    for attempt in range(1, max_attempts + 1):
        text, used = llm.ask_claude(SYSTEM_PROMPT, prompt)
        tokens = {k: tokens[k] + used[k] for k in tokens}
        problems = check_draft(text, profile)
        if not problems:
            return {"script": text, "passed": True, "attempts": attempt, "problems": [], "tokens": tokens}
        prompt = build_prompt(profile) + "\n\nYour last draft broke these rules, fix them: " + "; ".join(problems)
    return {"script": text, "passed": False, "attempts": attempt, "problems": problems, "tokens": tokens}
