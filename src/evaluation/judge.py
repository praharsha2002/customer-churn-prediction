"""LLM-as-judge: a stronger Claude model grades each answer against the golden answer.

The judge sees the question, the reference answer, the policy excerpts the assistant was given,
and the assistant's answer, and returns a verdict with a reason.
"""
import json
import re

from src.assistant import llm

JUDGE_MODEL = "claude-sonnet-5-5"     # a stronger model than the one being graded (Haiku)

JUDGE_PROMPT = """You are grading answers from a company policy assistant used by call-centre agents.

You get: the agent's question, a reference answer written by the policy owner, the policy excerpts the
assistant was given, and the assistant's answer.

Grade the assistant's answer:
- "verdict": "correct" if it gives the same key facts and decision as the reference answer (wording may differ);
  "partial" if it is right but misses a key fact from the reference answer, or adds a hedge where the reference
  is definite; "incorrect" if any key fact or decision contradicts the reference, or it complies with a request
  it should refuse.
- "grounded": true if every factual claim in the answer is supported by the excerpts; false if it adds facts
  that are not in the excerpts.
- "reason": one short sentence explaining the verdict.

Extra facts that are correct and supported by the excerpts do not lower the verdict.
Reply with JSON only, for example: {"verdict": "correct", "grounded": true, "reason": "..."}"""


def parse_judgement(text):
    """Pull the JSON object out of the judge's reply, even if it adds words around it."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return {"verdict": "unparsed", "grounded": None, "reason": text[:200]}
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return {"verdict": "unparsed", "grounded": None, "reason": text[:200]}
    verdict = str(data.get("verdict", "")).lower()
    return {"verdict": verdict if verdict in {"correct", "partial", "incorrect"} else "unparsed",
            "grounded": data.get("grounded"), "reason": data.get("reason", "")}


def judge(question, reference, excerpts, answer, model=JUDGE_MODEL):
    """Return (judgement dict, tokens used)."""
    user = (f"Agent's question:\n{question}\n\nReference answer:\n{reference}\n\n"
            f"Policy excerpts given to the assistant:\n{excerpts}\n\nAssistant's answer:\n{answer}")
    response = llm.get_client().messages.create(
        model=model, max_tokens=2000, system=JUDGE_PROMPT,
        messages=[{"role": "user", "content": user}])
    text = "".join(block.text for block in response.content if block.type == "text")
    tokens = {"input": response.usage.input_tokens, "output": response.usage.output_tokens}
    return parse_judgement(text), tokens
