"""The safety checks from CW-8: the script guardrail and the citation parser."""
import subprocess
import sys

import pytest

from src.assistant.drafting import check_draft
from src.assistant.llm import PROJECT_ROOT
from src.assistant.policy_qa import extract_citations

PROFILE = {"recommended_offers": [{"code": "OF-07"}, {"code": "OF-03"}]}


def test_clean_script_passes():
    script = "Hi, I'm checking in on your service.\nOFFERS USED: OF-07, OF-03"
    assert check_draft(script, PROFILE) == []


@pytest.mark.parametrize("phrase", ["predicted", "likely to leave", "our model", "AI", "churn score"])
def test_forbidden_phrases_are_caught(phrase):
    script = f"Hello, {phrase} says hi.\nOFFERS USED: OF-07, OF-03"
    assert any("forbidden phrase" in p for p in check_draft(script, PROFILE))


def test_word_boundaries_avoid_false_alarms():
    script = "We maintain your plan and said hi.\nOFFERS USED: OF-07, OF-03"
    assert check_draft(script, PROFILE) == []


def test_unauthorised_and_missing_offers_are_caught():
    problems = check_draft("Here is OF-02.\nOFFERS USED: OF-02", PROFILE)
    assert any("not allowed" in p for p in problems)
    assert any("not used" in p for p in problems)


def test_missing_offers_line_is_caught():
    assert "missing 'OFFERS USED' line" in check_draft("Hi there.", PROFILE)


@pytest.mark.parametrize("text, expected", [
    ("Cap [RET-001 §2].", ["RET-001 §2"]),
    ("Cap [RET-001 §2.1].", ["RET-001 §2"]),
    ("Total [RET-001 §2.2, §4.2].", ["RET-001 §2", "RET-001 §4"]),
    ("See [RET-003 §2.3; RET-001 §2.1, §2.3].", ["RET-001 §2", "RET-003 §2"]),
    ("No citations here.", []),
])
def test_citation_parser_handles_every_format(text, expected):
    assert extract_citations(text) == expected


def test_policy_documents_pass_their_checker():
    result = subprocess.run([sys.executable, "src/check_policies.py"], cwd=PROJECT_ROOT,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout[-2000:]
