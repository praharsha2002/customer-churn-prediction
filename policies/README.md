# ConnectWave Retention Policies

These are the company policy documents the AI Retention Assistant (CW-8) searches to answer agents' questions.

> ConnectWave Telecom and these policies are fictional. They were written for a portfolio project, and their numbers are kept consistent with the project's analysis (CW-5 and CW-6).

| Doc ID | Title | Answers questions like |
| --- | --- | --- |
| RET-001 | Retention Offer Catalogue | What can I offer? How much? Which offer fits which risk reason? |
| RET-002 | Retention Targeting and Eligibility Policy | Who is on the call list? Who must never be called? What is the control group? |
| RET-003 | Retention Agent Call Guidelines | What do I say? What must I never say? How do I record the call? |
| RET-004 | Discount Approval and Escalation Policy | Who approves offers above the cap? What do I do with a complaint? |
| RET-005 | Fair Treatment and Customer Data Policy | Is the model fair? What data can I put into the assistant? |
| RET-006 | Cancellation Requests Policy | What if the customer wants to cancel? What are the termination fees? |

## How the documents are written

- Every file starts with metadata (doc ID, owner, version, effective date, review date).
- Sections are numbered (`## 2. Budget rules`) and clauses are numbered (`2.1`), so the assistant can cite an exact source, for example "RET-001 §2.1".
- Each clause states one rule, in plain English, with the exact numbers.

## Checking the documents

Run `python src/check_policies.py` from the project folder. It checks the metadata, the section numbering, the offer costs against the $50 offer cap, that every risk reason from CW-6 has an offer, that the numbers match `models/targeting_policy.json`, and that every test question in `eval/policy_questions.csv` points to a real section.
