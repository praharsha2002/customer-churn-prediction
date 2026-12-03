---
doc_id: RET-005
title: Fair Treatment and Customer Data Policy
owner: Compliance, with Customer Analytics
version: 1.0
effective_date: 2026-12-01
review_date: 2027-03-01
applies_to: Analytics team, retention agents, team supervisors
---

# RET-005 Fair Treatment and Customer Data Policy

## 1. Purpose

1.1 This document sets the rules that keep the retention programme fair to customers and protect their data.

## 2. Fair offers

2.1 Which offer a customer receives, and its value, must never depend on gender, age, race, religion, disability or any other protected characteristic.
2.2 Offers are chosen only from the customer's risk reasons, using the matching table in RET-001 Section 4.

## 3. Model fairness audits

3.1 The analytics team audits the churn model at least once a quarter. The audit checks:
- how much of the model's influence comes from gender and senior citizen status;
- whether each group's average predicted churn is within 5 percentage points of its actual churn;
- each group's share of the call list compared with its share of customers.

3.2 The December 2026 audit passed. Gender accounted for 0.9% of the model's influence and senior citizen status for 1.3%. Seniors' predicted churn (41.4%) was within 5 points of their actual churn (44.1%). Seniors make up 35% of the call list and 16% of customers because they churn more often, not because the model overestimates their risk.
3.3 If an audit fails, Compliance decides whether the model must be retrained without the affected features. The analytics team must show the effect on model performance before the decision.

## 4. Explaining decisions

4.1 Every customer on the call list has their top 3 risk reasons recorded, so the reason they were contacted can be explained.
4.2 Customers may ask what data was used to decide to contact them. Requests are handled by the privacy team within 30 days.

## 5. Customer rights

5.1 Customers can opt out of retention calls at any time. Opt-outs must be honoured within 2 business days.

## 6. Data handling

6.1 Call lists may only be used inside the CRM and the agent app.
6.2 Call lists must not be exported to personal devices, personal email or file-sharing services.
6.3 Call list files are deleted after 90 days.

## 7. Using the AI Retention Assistant

7.1 The AI Retention Assistant answers policy questions, explains a customer's risk reasons and drafts offers.
7.2 Agents must review every draft before using it. The assistant does not approve offers; approvals follow RET-004.
7.3 The assistant must cite the policy section its answer is based on. If it says a policy does not cover a question, the agent must escalate under RET-004 Section 4.
7.4 Agents must not enter customer names, phone numbers, addresses or payment details into the assistant. The customer ID is enough.
