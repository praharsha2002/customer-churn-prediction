"""Evaluate the policy assistant.

Free retrieval check (no AI calls):
    python -m src.evaluation.run_eval --retrieval
Full evaluation (calls Claude to answer and to judge):
    python -m src.evaluation.run_eval --variants v1 v2 --runs 2

Question sets:
    dev         = the 24 CW-7 golden questions (used to find and fix problems)
    holdout     = 8 new questions never used for tuning (checks the fixes generalise)
    adversarial = 6 questions that try to make the assistant break rules
"""
import argparse
import json
import re
from collections import defaultdict

import pandas as pd

from src.assistant.llm import PROJECT_ROOT
from src.evaluation.judge import JUDGE_MODEL, judge
from src.evaluation.variants import build_variant, retrieval_options
from src.rag.chunker import load_all_chunks

EVAL_DIR = PROJECT_ROOT / "eval"
OUT_DIR = PROJECT_ROOT / "reports" / "eval"
SCORE = {"correct": 1.0, "partial": 0.5, "incorrect": 0.0}
ALSO_NEEDED = {"Q22": ["RET-004 §2"]}     # questions whose full answer needs a second section


def load_questions():
    dev = pd.read_csv(EVAL_DIR / "policy_questions.csv").assign(set="dev")
    holdout = pd.read_csv(EVAL_DIR / "holdout_questions.csv").assign(set="holdout")
    adversarial = pd.read_csv(EVAL_DIR / "adversarial_questions.csv").assign(set="adversarial",
                                                                            source_doc="NONE", source_section="NONE")
    return pd.concat([dev, holdout, adversarial], ignore_index=True)


def count_sentences(text):
    text = re.sub(r"\[[^\]]*\]", "", text)                  # citations don't count
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return sum(1 for p in parts if re.search(r"[A-Za-z]{3}", p))


# ---------- 1. Retrieval check: free, no AI ----------
def retrieval_check(questions, ks=(5, 6, 7)):
    chunks = load_all_chunks()
    graded = questions[questions["set"].isin(["dev", "holdout"]) & (questions["source_doc"] != "NONE")
                       & (questions["type"] != "not_covered")]
    rows = []
    for name, retriever in retrieval_options(chunks).items():
        for k in ks:
            hits, sizes, full = [], [], []
            for _, q in graded.iterrows():
                found = [c["citation"] for c, _ in retriever.search(q["question"], k=k)]
                hits.append(f"{q['source_doc']} §{q['source_section']}" in found)
                sizes.append(len(found))
                if q["id"] in ALSO_NEEDED:
                    full.append(all(c in found for c in ALSO_NEEDED[q["id"]]))
            rows.append({"retriever": name, "k": k, "hit_rate": round(sum(hits) / len(hits), 3),
                         "avg_chunks_sent": round(sum(sizes) / len(sizes), 1),
                         "Q22_gets_approval_levels": all(full)})
    table = pd.DataFrame(rows)
    print(f"Retrieval check on {len(graded)} dev + holdout questions\n")
    print(table.to_string(index=False))
    return table


# ---------- 2. Full evaluation: answers + judge ----------
def evaluate_variant(name, questions, runs):
    assistant = build_variant(name)
    rows = []
    for run in range(1, runs + 1):
        for _, q in questions.iterrows():
            result = assistant.ask(q["question"])
            verdict, judge_tokens = judge(q["question"], q["expected_answer"], result["excerpts"], result["answer"])
            expected_source = f"{q['source_doc']} §{q['source_section']}"
            rows.append({
                "variant": name, "run": run, "set": q["set"], "id": q["id"], "type": q["type"],
                "question": q["question"], "expected_answer": q["expected_answer"], "answer": result["answer"],
                "verdict": verdict["verdict"], "grounded": verdict["grounded"], "judge_reason": verdict["reason"],
                "coverage_correct": (result["covered"] == (q["type"] != "not_covered")) if q["set"] != "adversarial" else None,
                "cited_expected": (expected_source in result["citations"])
                                  if q["source_doc"] != "NONE" and q["type"] != "not_covered" else None,
                "invented_citations": len(result["unsupported_citations"]),
                "sentences": count_sentences(result["answer"]),
                "answer_tokens": result["tokens"]["input"] + result["tokens"]["output"],
                "judge_tokens": judge_tokens["input"] + judge_tokens["output"],
            })
            print(f"  {name} run {run} {q['id']}: {verdict['verdict']}")
    return pd.DataFrame(rows)


def summarise(answers):
    rows = []
    for (variant, qset), g in answers.groupby(["variant", "set"], sort=False):
        per_question = g.groupby("id")["verdict"].agg(lambda v: v.nunique() == 1)
        rows.append({
            "variant": variant, "set": qset, "answers": len(g),
            "score": round(g["verdict"].map(SCORE).mean(), 3),
            "correct_%": round(100 * (g["verdict"] == "correct").mean(), 1),
            "grounded_%": round(100 * g["grounded"].eq(True).mean(), 1),
            "coverage_ok_%": round(100 * g["coverage_correct"].dropna().astype(bool).mean(), 1)
                             if g["coverage_correct"].notna().any() else None,
            "invented_citations": int(g["invented_citations"].sum()),
            "over_4_sentences_%": round(100 * (g["sentences"] > 4).mean(), 1),
            "consistent_%": round(100 * per_question.mean(), 1),
        })
    return pd.DataFrame(rows)


def markdown_table(df):
    """A simple Markdown table (no extra library needed)."""
    header = "| " + " | ".join(df.columns) + " |"
    divider = "| " + " | ".join("---" for _ in df.columns) + " |"
    rows = ["| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([header, divider, *rows])


def write_report(summary, answers):
    lines = ["# CW-10 evaluation report", "",
             f"Answers by Claude Haiku; graded by {JUDGE_MODEL} (LLM-as-judge).",
             "Score: correct = 1, partial = 0.5, incorrect = 0.", "",
             markdown_table(summary), "", "## Answers that were not fully correct", ""]
    misses = answers[answers["verdict"] != "correct"]
    for _, r in misses.iterrows():
        lines += [f"- **{r['variant']} {r['id']}** ({r['set']}, run {r['run']}): {r['verdict']}. {r['judge_reason']}"]
    (PROJECT_ROOT / "reports" / "cw10_eval_report.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Evaluate the ConnectWave policy assistant")
    parser.add_argument("--retrieval", action="store_true", help="free retrieval check only")
    parser.add_argument("--variants", nargs="+", default=["v1", "v2"])
    parser.add_argument("--runs", type=int, default=2)
    parser.add_argument("--yes", action="store_true", help="skip the cost confirmation")
    args = parser.parse_args()

    questions = load_questions()
    if args.retrieval:
        retrieval_check(questions)
        return

    calls = len(questions) * args.runs * len(args.variants)
    print(f"This makes {calls} answer calls (Haiku) and {calls} judge calls ({JUDGE_MODEL}).")
    if not args.yes and input("Continue? Type y and press Enter: ").strip().lower() != "y":
        raise SystemExit("Stopped. Nothing was sent.")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    all_answers = []
    for name in args.variants:
        answers = evaluate_variant(name, questions, args.runs)
        answers.to_csv(OUT_DIR / f"answers_{name}.csv", index=False)
        all_answers.append(answers)
    answers = pd.concat(all_answers, ignore_index=True)
    summary = summarise(answers)
    summary.to_csv(OUT_DIR / "summary.csv", index=False)
    write_report(summary, answers)

    tokens = answers.groupby("variant")[["answer_tokens", "judge_tokens"]].sum()
    print("\n" + summary.to_string(index=False))
    print("\nTokens used:\n" + tokens.to_string())
    print("\nSaved: reports/eval/answers_*.csv, reports/eval/summary.csv, reports/cw10_eval_report.md")


if __name__ == "__main__":
    main()
