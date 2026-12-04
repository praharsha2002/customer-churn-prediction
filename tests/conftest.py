"""Shared test setup.

Claude is replaced by a fake, so tests are free, fast and give the same result every time.
"""
import os
import re

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import pytest
from fastapi.testclient import TestClient

from src.assistant import llm


def fake_claude(system, user, max_tokens=1500):
    """Stand-in for Claude: returns a well-behaved answer or script."""
    if "call scripts" in system:
        codes = re.findall(r'"code": "(OF-\d+)"', user)
        script = ("Hi, this is Sam from ConnectWave, checking in on your service.\n"
                  "Here's what I can offer today.\n"
                  f"OFFERS USED: {', '.join(codes)}")
        return script, {"input": 500, "output": 60}
    citations = re.findall(r"^\[(RET-\d{3} §\d+)\]", user, re.MULTILINE)
    return f"The cap is $50 per customer [{citations[0]}].", {"input": 900, "output": 40}


@pytest.fixture(autouse=True)
def no_real_claude(monkeypatch):
    """Every test uses the fake. A test that reached the real API would fail instead of costing money."""
    monkeypatch.setattr(llm, "ask_claude", fake_claude)
    monkeypatch.setattr(llm, "get_client", lambda: pytest.fail("A test tried to call the real Claude API"))


@pytest.fixture(scope="session")
def client():
    """One test server for the whole test run (the model loads once)."""
    from app.main import app
    with TestClient(app) as test_client:
        yield test_client
