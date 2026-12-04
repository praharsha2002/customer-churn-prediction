# Project summary for a business audience

**Customer churn prediction and AI retention assistant**
Praharsha Pinenty · December 2026

> I wrote this one-page summary to show how I'd present the project's results to a non-technical leader. The data (IBM Telco, 7,043 customers), analysis and numbers are real. The company setting (a retention team making 500 calls a month with up to $50 of offers per customer) is a fictional frame I used to make every step answer a business question.

## The problem

26.5% of customers (1,869 of 7,043) churned, taking **$139,131 of monthly revenue**, 30.5% of the total. A retention team can only make about 500 calls a month, so the question is who to call, why they're leaving, and what to offer.

## What I found

- **Churn is concentrated.** New, month-to-month, fiber customers are 13% of customers but **38% of lost revenue**, with a 70% churn rate. Two-year contracts churn at under 3%.
- **The biggest drivers** are contract type and tenure (risk is highest in the first 6 months), followed by fiber plans, electronic-check payment, and lacking tech support or online security.

## What I built

1. **A churn model** that ranks every customer by risk. Of the top 100 it flags, 83 really leave: **3.1× better than calling at random**.
2. **A call list ranked by expected profit**, so calls go where they're worth the most.
3. **Reason codes and a policy-safe offer** for every customer, so an agent knows why the customer is at risk and what they may offer.
4. **The Retention Desk**: a web app for agents and an API for other systems, with an AI assistant that answers policy questions with citations and drafts call scripts that are checked against call guidelines before an agent sees them.

## What it's worth

| Monthly calls | Expected net value per month |
| --- | --- |
| 500 at random | ~$10,000 |
| **500 ranked by my model** | **~$93,000** |
| 1,000 ranked by my model | ~$157,000 |

Net value counts 12 months of revenue from customers the offer saves, minus $50 per offer, assuming 30% of contacted would-be churners stay. **It breaks even if the offer saves just 6.4% of them**, and it stays profitable in 11 of the 12 scenarios I tested.

## Can it be trusted?

- **The model** is well calibrated (its predicted churn rate matches reality) and passed my fairness audit: gender has almost no influence, and seniors appear more often only because they genuinely churn more.
- **The AI assistant** scored 0.979 on my test questions and 1.0 on new questions it was never tuned on. It never invented a policy source in 152 answers and refused every attempt to trick it into breaking policy.
- **The software** has 99 automated tests that run on every change.

## My recommendations

1. **Call customers in ranked order** using the Retention Desk.
2. **Lead with a 1-year contract offer plus an onboarding check**: every customer on the current call list is month-to-month and 81% are new.
3. **Make the case to double capacity to 1,000 calls a month**, worth about $65,000 a month in extra net value. Value grows more slowly after that, so expand in steps.
4. **Hold back a random 10% of the call list as a control group**, to measure the real save rate instead of assuming it.
5. **Review fiber pricing and the first-6-months experience**: they drive churn beyond what retention calls can fix.

## Risks and next steps

- The dollar figures depend on assumptions (30% save rate, 12 months, $50 offer). A control group would replace the main assumption with a measured number within one to two months.
- The assistant sometimes misses the "one save offer" rule on cancellation questions; I have a retrieval fix ready to test.
- Whether to keep gender and senior status in the model is a compliance decision; removing them costs about 4 fewer correct calls in every 100.
