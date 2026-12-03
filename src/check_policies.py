"""Check the retention policy documents before the AI assistant uses them.

Run from the project folder:  python src/check_policies.py
Exits with code 1 if any check fails, so it can run automatically later (for example in CI).
"""
import csv
import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
POLICY_DIR = PROJECT_ROOT / "policies"
POLICY_FILE = PROJECT_ROOT / "models" / "targeting_policy.json"
EVAL_FILE = PROJECT_ROOT / "eval" / "policy_questions.csv"

REQUIRED_KEYS = ["doc_id", "title", "owner", "version", "effective_date", "review_date", "applies_to"]

# The risk reasons the CW-6 agent app shows (REASON_TEXT in notebook 06) that need an offer
CW6_REASONS = [
    "On a month-to-month contract",
    "New customer (short tenure)",
    "High monthly bill",
    "Fiber optic plan",
    "No tech support",
    "No online security",
    "Pays by electronic check",
]

failures = []


def check(condition, message):
    """Print a tick or a cross, and remember failures."""
    print(("  PASS  " if condition else "  FAIL  ") + message)
    if not condition:
        failures.append(message)


def read_front_matter(text):
    """Return the key: value pairs between the first two '---' lines."""
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        return {}
    meta = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return meta


def section_numbers(text):
    """Return the numbers of '## N. Title' headings, in order."""
    return re.findall(r"^## (\d+)\. ", text, re.MULTILINE)


# ---------- 1. Every document: metadata and numbering ----------
print("\n1. Document structure")
docs = {}
for path in sorted(POLICY_DIR.glob("RET-*.md")):
    text = path.read_text(encoding="utf-8")
    meta = read_front_matter(text)
    sections = section_numbers(text)
    doc_id = meta.get("doc_id", "?")
    docs[doc_id] = {"text": text, "sections": sections}

    missing = [k for k in REQUIRED_KEYS if not meta.get(k)]
    check(not missing, f"{path.name}: metadata complete {'' if not missing else missing}")
    check(path.name.startswith(doc_id), f"{path.name}: file name matches doc_id {doc_id}")
    expected = [str(i) for i in range(1, len(sections) + 1)]
    check(sections == expected, f"{path.name}: sections numbered 1..{len(sections)} with no gaps")
    check("## 1. Purpose" in text, f"{path.name}: starts with a Purpose section")

check(len(docs) == 6, f"found 6 policy documents (found {len(docs)})")

# ---------- 2. Offer catalogue rules ----------
print("\n2. Offer catalogue (RET-001)")
policy = json.loads(POLICY_FILE.read_text())
cap = policy["offer_cost"]
catalogue = docs["RET-001"]["text"]

offers = re.findall(r"^\| (OF-\d+) \|.*?\| \$(\d+) \|", catalogue, re.MULTILINE)
offer_codes = {code for code, _ in offers}
check(len(offers) == 8, f"8 offers found in the catalogue table (found {len(offers)})")
for code, cost in offers:
    check(int(cost) <= cap, f"{code} costs ${cost}, within the ${cap} offer cap")

for reason in CW6_REASONS:
    row = re.search(rf"^\| {re.escape(reason)} \| (OF-\d+) \|", catalogue, re.MULTILINE)
    check(bool(row) and row.group(1) in offer_codes, f"risk reason '{reason}' has a first-choice offer")

# ---------- 3. Numbers match the CW-5 targeting policy ----------
print("\n3. Numbers match models/targeting_policy.json")
targeting = docs["RET-002"]["text"]
save_rate_text = f"{round(policy['save_rate'] * 100)}% save rate"
check(save_rate_text in targeting, f"RET-002 states the {save_rate_text}")
check(f"{policy['months_kept']} months" in targeting, f"RET-002 states {policy['months_kept']} months of value")
check(f"${cap} offer cost" in targeting, f"RET-002 states the ${cap} offer cost")
check(f"top {policy['monthly_capacity']} customers" in targeting, f"RET-002 states the top {policy['monthly_capacity']} customers")
breakeven_text = f"{policy['break_even_save_rate'] * 100:.1f}%"
check(breakeven_text in targeting, f"RET-002 states the {breakeven_text} break-even save rate")
check(f"${cap} in any rolling 12-month period" in catalogue, f"RET-001 offer cap is ${cap}")

# ---------- 4. Test questions point to real sections ----------
print("\n4. Evaluation questions (eval/policy_questions.csv)")
with open(EVAL_FILE, encoding="utf-8") as f:
    questions = list(csv.DictReader(f))
check(len(questions) >= 20, f"at least 20 test questions (found {len(questions)})")
for q in questions:
    if q["source_doc"] == "NONE":
        check(q["type"] == "not_covered", f"{q['id']}: no source, marked not_covered")
        continue
    doc = docs.get(q["source_doc"])
    ok = doc is not None and q["source_section"] in doc["sections"]
    check(ok, f"{q['id']}: {q['source_doc']} section {q['source_section']} exists")

# ---------- Result ----------
print()
if failures:
    print(f"{len(failures)} check(s) FAILED")
    sys.exit(1)
print("All policy checks passed")
