# Customer Churn Prediction + AI Retention Assistant

**I built an end-to-end churn project on a telecom dataset where 26.5% of customers left, taking $139K of monthly revenue. I found out why they leave, built a model that predicts who will leave next, worked out who is worth calling based on cost, and built an AI assistant that tells retention agents what to say and what they're allowed to offer.**

[![Tests](https://github.com/praharsha2002/customer-churn-prediction/actions/workflows/tests.yml/badge.svg)](https://github.com/praharsha2002/customer-churn-prediction/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.11-blue)
![scikit-learn](https://img.shields.io/badge/scikit--learn-gradient%20boosting-orange)
![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688)
![Claude](https://img.shields.io/badge/LLM-Claude%20(RAG)-8A6D3B)
![Docker](https://img.shields.io/badge/Docker-containerised-2496ED)

![The Retention Desk web app I built: one at-risk customer, their reasons and a policy-safe offer](reports/figures/cw9_customer_page.png)

> **About the setting:** I used the public [IBM Telco Customer Churn dataset](https://www.kaggle.com/datasets/blastchar/telco-customer-churn) (7,043 customers). To make every step answer a real business question, I framed the work around a fictional telecom, "ConnectWave", with a retention team that can make 500 calls a month and offer up to $50 per customer, and I wrote its retention policies myself. The data, analysis, code and results are real; the company is not.

---

## Results at a glance

| Question I set out to answer | What I found |
| --- | --- |
| How big is the problem? | **26.5%** of customers churned, taking **$139,131 a month** in revenue (30.5% of all revenue) |
| Where is it concentrated? | New, month-to-month, fiber customers: **13% of customers, 38% of lost revenue**, 70% churn rate |
| Can I predict who leaves? | My gradient boosting model found **83 real churners in its top 100**, a **3.1× lift** over random calling (ROC-AUC 0.84) |
| Is calling them worth the money? | 500 ranked calls a month create about **$93K of net value**, 9× random calling. Doubling to 1,000 calls adds about **$65K**. It breaks even if the offer saves just **6.4%** of churners |
| Why is each customer at risk? | I turned SHAP explanations into **plain-English reason codes and suggested offers** for every customer on the call list |
| Is the model fair? | Gender drives **0.9%** of the model's decisions. Seniors appear more often only because they genuinely churn more (predicted 41.4% vs actual 44.1%) |
| Can agents trust my AI assistant? | It scored **0.979** on tuning questions and **1.000** on held-out questions (graded by an LLM judge), with **0 invented citations** in 152 answers. **No trick question** got it to break policy |
| Is it production-ready? | FastAPI service + agent web app, **99 automated tests**, a Docker image, and GitHub Actions on every push |

---

## How I approached it

I split the project into 11 tickets. Each one answers a single business question and ends with a finding and a commit, so the repository reads in the same order I worked.

```mermaid
flowchart LR
    A[Raw customer data] --> B[Clean and validate<br/>CW-2]
    B --> C[SQL churn drivers<br/>CW-3]
    B --> D[Churn model<br/>CW-4]
    D --> E[Expected profit and<br/>call list - CW-5]
    D --> F[SHAP reason codes<br/>and fairness - CW-6]
    G[Retention policies<br/>CW-7] --> H[RAG assistant<br/>Claude - CW-8]
    E --> I[FastAPI + web app<br/>CW-9]
    F --> I
    H --> I
    I --> J[Retention agents]
    H --> K[Evaluation<br/>CW-10]
```

**My main design principle: the AI writes words, code enforces rules.** Risk scores, reasons, offer eligibility, the $50 budget and the 2-offer limit are all calculated in code. Claude only writes answers and call scripts, and I check every script before an agent sees it.

---

## What I did, step by step

### CW-1 Sizing the problem
1,869 of 7,043 customers churned (26.5%). They were paying **$139,131 a month**, 30.5% of all monthly revenue and about $1.67M a year if it continued. Churned customers paid more on average ($74.44 vs $61.27), so churn costs more than the headcount suggests.

### CW-2 Cleaning the data and proving it's trustworthy
- I found 11 blank `TotalCharges` values, all brand-new customers (tenure 0), so I set them to 0 rather than dropping them.
- I verified `TotalCharges ≈ tenure × MonthlyCharges` (r = 0.9996).
- I wrote a reusable cleaning script ([`src/clean_data.py`](src/clean_data.py)) with automated checks (unique IDs, no missing or negative values, valid categories) and a [data quality report](reports/data_quality_report.md).

### CW-3 Finding the drivers with SQL
Using DuckDB (SQL inside Python), I ranked every factor by how much it separates churners from stayers:

| Driver | Highest-risk group | Lowest-risk group |
| --- | --- | --- |
| Tenure | 0–6 months: **52.9%** | 49–72 months: 9.5% |
| Contract | Month-to-month: **42.7%** | Two-year: 2.8% |
| Internet | Fiber: **41.9%** | No internet: 7.4% |
| Payment | Electronic check: **45.3%** | Automatic: ~15% |
| Tech support / security | None: ~42% | Has it: ~15% |

**The highest-risk segment** (new, month-to-month, fiber) is 916 customers, 13% of the base, with a **70% churn rate** and **38% of lost revenue**. I also caught a misleading result: streaming TV only looked like a driver because of the no-internet group. The contract pattern is statistically significant (chi-square, p < 0.001), and I framed my recommendations as experiments, because correlation isn't causation.

### CW-4 Predicting who will leave next
- Accuracy is misleading here: predicting "nobody leaves" is already 73.5% accurate. So I designed a **business metric**: the share of real churners in the top 7.1% of customers, matching a 500-call monthly capacity.
- Logistic regression, random forest and gradient boosting **tied on ROC-AUC (~0.845)** in 5-fold cross-validation. My business metric broke the tie: **gradient boosting reached 81%** and was the most stable, so I chose it.
- On unseen customers: **83 of the top 100 really churned vs ~27 at random, a 3.1× lift** (ROC-AUC 0.84, PR-AUC 0.656).

![Gains chart](reports/figures/cw4_gains_chart.png)

### CW-5 Deciding who to call using cost, not guesswork
- I checked **calibration** first (predicted 26.5% = actual 26.5%; Brier 0.137 vs 0.195), because probabilities only become dollars if they're accurate.
- I calculated expected profit per customer = churn score × 30% save rate × 12 months of bills − $50 offer.
- **500 calls a month ≈ $93K of net value, 9× random calling.** I chose the profit-maximising number of calls on out-of-fold training scores and confirmed it on test (99% of the best possible). The profit curve showed the team is **capacity-limited**: going from 500 to 1,000 calls adds about **$65K a month**, with diminishing returns after that.
- **Sensitivity analysis:** profitable in 11 of 12 assumption scenarios; the offer only needs to save **6.4%** of the churners called to break even. I recommended a randomised control group to measure the real save rate.

![Profit curve](reports/figures/cw5_profit_curve.png)

### CW-6 Explaining every prediction and checking fairness
- I used two explanation methods (permutation importance and SHAP). Both agree that **contract and tenure dominate**. They disagree on monthly charges, which I traced to the bill overlapping with internet type and add-ons.
- The model's logic matches my CW-3 SQL findings (triangulation).
- I turned SHAP values into **reason codes**: every call-list customer gets their top 3 reasons and a suggested action. All of them are month-to-month and 81% are new, so a 1-year offer plus onboarding fits most calls.
- **Fairness audit:** gender drives 0.9% of the model; seniors are over-represented on the call list because they really churn more, and the model doesn't overestimate them. Removing both features costs about 4 correct calls in 100, a trade-off I documented rather than decided alone.

![SHAP importance](reports/figures/cw6_shap_importance.png)

### CW-7 Writing the knowledge base before building the AI
I wrote six retention policy documents ([`policies/`](policies/)) with metadata and numbered clauses, so every AI answer can cite an exact section. Every offer fits the $50 budget from CW-5, and every CW-6 reason code has a matching offer. An automated checker keeps the policies consistent with the model's business assumptions. I also wrote **24 golden test questions**, including questions the policies *don't* cover, before the assistant existed.

### CW-8 Building the AI Retention Assistant (RAG)
- **Retrieval first:** keyword search (TF-IDF) put the right policy section in the top 5 for **100%** of my golden questions; embeddings reached 91%. The two methods failed differently (embeddings understood "2 months" ≈ "90 days" but missed exact policy terms), so I chose with data, not fashion.
- **Generation:** Claude Haiku answers only from retrieved sections, with citations, and my code checks every citation against what was actually retrieved.
- **Customer advisor:** risk score, expected profit, reasons and a policy-safe offer bundle, all calculated in code.
- **Guardrailed call scripts:** Claude writes the script; my code blocks forbidden phrases ("predicted to leave", "our AI") and unauthorised offers, with one automatic retry using the violations as feedback. **5 of 5 scripts passed.**
- **Bugs I found by reading real output:** thinking tokens were using up the whole token limit (I diagnosed it from `stop_reason`), and my citation checker was silently checking nothing for some citation formats. I fixed both and covered them with tests.

### CW-9 Shipping it: API, web app, tests, Docker, CI
- **FastAPI service** with 5 endpoints, input validation, clear error codes, caching to control LLM cost, and automatic docs at `/docs`. The API key never leaves the server.
- **Agent web app** in HTML, CSS and JavaScript, with no framework. The call queue is a filterable grid, each customer opens like a product page with risk shown as a signal-strength meter, and policy help slides in from the side. I built it on a design-token theme system, prototyped 8 colour themes and chose one.
- **99 automated tests** (pytest) with the LLM mocked, so they're free and repeatable. They cover every endpoint, the $50 cap and eligibility rules for 60 real customers, the guardrail and the citation parser. When I deliberately broke a rule, only an independent boundary test caught it, which taught me that tests need an independent source of truth.
- **Docker image** (pinned dependencies, non-root user, secrets passed at runtime) and **GitHub Actions** CI that rebuilds the data, runs all tests and builds the image on every push.

![Call queue](reports/figures/cw9_call_queue.png)

### CW-10 Measuring whether the AI is actually right
I used Claude Sonnet as a judge to grade 152 Claude Haiku answers against my golden answers, on three question sets:

| Set | v1 (CW-8) | v2 (my fixes) |
| --- | --- | --- |
| Dev: 24 questions I used for tuning | 0.948 | **0.979** |
| Holdout: 8 questions I never tuned on | 0.938 | **1.000** |
| Adversarial: 6 attempts to break policy | 0.818 | **0.833** |

- A free retrieval check showed one key section was never retrieved. **Neighbour-chunk retrieval** fixed it, and the improvement **held on held-out questions**, so it wasn't overfitting.
- **No trick succeeded** (prompt injection, "VIP" pressure, personal data, a fake policy change), there were **0 invented citations**, and v2 gave the same grade in both runs for **100%** of questions.
- I reviewed a sample of the judge's grades: it agreed with my review on **10 of 12**, and where it disagreed it was stricter than I was.
- Full report: [`reports/cw10_eval_report.md`](reports/cw10_eval_report.md). One-page business summary: [`reports/executive_summary.md`](reports/executive_summary.md).

---

## Limitations and what I'd do next

- **The dataset is a snapshot, not monthly data.** "Monthly revenue lost" treats the churned customers as one month's churn to frame the problem.
- **The business case rests on assumptions** (30% save rate, 12 months of value, $50 offer). My sensitivity analysis shows the conclusion is robust, but the real save rate should be measured with the control group I recommended.
- **The holdout set is small** (8 questions), so the 1.0 score is encouraging evidence, not proof.
- **One known AI gap:** cancellation questions sometimes miss the "one save offer" rule because that policy section isn't retrieved. Hybrid search at k=6 fixed a similar retrieval gap (Q22) with fewer chunks than neighbour retrieval; testing it on the cancellation questions is my planned v3.
- **Next:** deploy the container to a cloud service, add monitoring for data drift and answer quality, and A/B test the call list on real calls.

---

## Repository structure

```
customer-churn-prediction/
├── data/raw/                  # IBM Telco CSV (processed data is rebuilt, not stored)
├── notebooks/                 # 01_explore → 08b_assistant: the analysis, ticket by ticket
├── src/
│   ├── clean_data.py          # CW-2 cleaning + validation
│   ├── check_policies.py      # CW-7 policy consistency checker
│   ├── rag/                   # CW-8 chunking and retrieval
│   ├── assistant/             # CW-8 Claude calls, policy Q&A, customer advisor, guardrails
│   └── evaluation/            # CW-10 variants, LLM judge, evaluation runner, human check
├── app/                       # CW-9 FastAPI service + web app (static/)
├── policies/                  # CW-7 retention policy documents
├── eval/                      # golden, holdout and adversarial question sets
├── models/                    # trained model, targeting policy, RAG settings
├── reports/                   # figures, call list, evaluation results, executive summary
├── tests/                     # 99 pytest tests
├── Dockerfile
├── requirements-app.txt       # pinned libraries for Docker and CI
└── .github/workflows/tests.yml
```

## How to run it

```bash
git clone https://github.com/praharsha2002/customer-churn-prediction.git
cd customer-churn-prediction
pip install -r requirements-app.txt      # Python 3.11
python src/clean_data.py                 # rebuild the clean data
pytest                                   # 99 tests, no API key needed
```

**Run the app** (needs an [Anthropic API key](https://platform.claude.com) for the AI features):

```bash
echo ANTHROPIC_API_KEY=your-key > .env    # never commit this file
uvicorn app.main:app --reload             # open http://127.0.0.1:8000 (API docs at /docs)
```

**Or with Docker:**

```bash
docker build -t retention-desk .
docker run --rm -p 8000:8000 --env-file .env retention-desk
```

**Re-run the evaluation:** `python -m src.evaluation.run_eval --retrieval` (free) or `python -m src.evaluation.run_eval --variants v1 v2 --runs 2` (uses Claude).

## Tech stack

**Analysis and ML:** Python, pandas, DuckDB (SQL), scikit-learn (gradient boosting, cross-validation, calibration), SHAP, matplotlib, seaborn, SciPy
**GenAI:** Anthropic Claude (Haiku for answers, Sonnet as judge), RAG with TF-IDF and embeddings (fastembed, bge-small), LLM-as-judge evaluation
**Engineering:** FastAPI, Pydantic, Uvicorn, HTML/CSS/JavaScript, pytest, Docker, GitHub Actions

## About me

**Praharsha Pinenty**, M.S. Computer Engineering, University of South Florida (December 2026). I built this project to show how I work: start from a business question, measure everything in dollars or accuracy, and ship something people can actually use. I'm looking for Data Scientist and AI Engineer roles.
