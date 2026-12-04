"""Check the LLM judge against your own judgement.

Step 1:  python -m src.evaluation.human_check --sample
         Writes eval/human_review.csv with 12 answers. Open it, read each answer, and type
         correct, partial or incorrect in the my_verdict column. Don't look at judge_verdict first.
Step 2:  python -m src.evaluation.human_check --score
         Shows how often the judge agreed with you, and lists every disagreement.
"""
import argparse

import pandas as pd

from src.assistant.llm import PROJECT_ROOT

ANSWERS = PROJECT_ROOT / "reports" / "eval" / "answers_v2.csv"
REVIEW = PROJECT_ROOT / "eval" / "human_review.csv"


def sample(n=12):
    answers = pd.read_csv(ANSWERS)
    first_run = answers[answers["run"] == 1]
    # include every non-correct verdict (the interesting cases), then fill up with random correct ones
    misses = first_run[first_run["verdict"] != "correct"]
    correct = first_run[first_run["verdict"] == "correct"]
    rest = correct.sample(min(len(correct), max(0, n - len(misses))), random_state=42)
    picked = pd.concat([misses, rest]).head(n).sample(frac=1, random_state=1)    # shuffle the order
    review = picked[["id", "set", "question", "expected_answer", "answer"]].copy()
    review["my_verdict"] = ""
    review["judge_verdict"] = picked["verdict"].values
    review.to_csv(REVIEW, index=False)
    print(f"Wrote {len(review)} answers to {REVIEW.name}. Fill in my_verdict (correct / partial / incorrect).")


def score():
    review = pd.read_csv(REVIEW)
    filled = review[review["my_verdict"].fillna("").str.strip() != ""].copy()
    if filled.empty:
        raise SystemExit("my_verdict is empty. Fill it in first.")
    filled["my_verdict"] = filled["my_verdict"].str.strip().str.lower()
    filled["agree"] = filled["my_verdict"] == filled["judge_verdict"]
    print(f"Judge agreed with you on {filled['agree'].sum()} of {len(filled)} answers "
          f"({100 * filled['agree'].mean():.0f}%).")
    for _, r in filled[~filled["agree"]].iterrows():
        print(f"  {r['id']}: you said {r['my_verdict']}, judge said {r['judge_verdict']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", action="store_true")
    parser.add_argument("--score", action="store_true")
    args = parser.parse_args()
    sample() if args.sample else score()
