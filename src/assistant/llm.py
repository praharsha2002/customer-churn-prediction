"""One small function for calling Claude, used by every part of the assistant."""
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL = "claude-haiku-5-5"          # fastest, cheapest Claude model

_client = None


def get_client():
    """Create the Anthropic client once, reading the key from .env (never from code)."""
    global _client
    if _client is None:
        load_dotenv(PROJECT_ROOT / ".env")
        if not os.getenv("ANTHROPIC_API_KEY"):
            raise RuntimeError("ANTHROPIC_API_KEY not found. Check the .env file in the project folder.")
        import anthropic
        _client = anthropic.Anthropic()
    return _client


def ask_claude(system, user, max_tokens=1500):
    """Send one message to Claude. Returns (reply text, tokens used)."""
    response = get_client().messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(block.text for block in response.content if block.type == "text")
    tokens = {"input": response.usage.input_tokens, "output": response.usage.output_tokens}
    return text.strip(), tokens
