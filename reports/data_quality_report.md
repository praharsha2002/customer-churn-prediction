# Data Quality Report – Telco Customer Churn

**Dataset:** 7,043 customers, 21 columns (IBM sample data via Kaggle)
**Cleaning script:** `src/clean_data.py` (rerun any time with `python src/clean_data.py`)

| Check | Finding | Decision | Reason |
|---|---|---|---|
| Duplicates | 0 duplicate rows; 7,043 unique customer IDs | No action | Each customer appears once |
| TotalCharges type | Stored as text | Converted to number | Calculations need numeric values |
| TotalCharges blanks | 11 blank values, all with tenure = 0 and Churn = No | Filled with 0 | New customers have not been billed yet |
| Value ranges | No negatives; tenure 0–72 months; MonthlyCharges ~$18–$119 | No action | All values plausible |
| SeniorCitizen format | 0/1 while other binary columns use Yes/No | Mapped to Yes/No | Consistent formats prevent errors |
| "No internet/phone service" values | Present in service columns | Kept for now | Decide during feature engineering (CW-4) |
| Consistency check | TotalCharges vs tenure × MonthlyCharges: r = 0.9996 | No action | Values are consistent |
| Column names | Mixed styles (customerID, TotalCharges) | Renamed to snake_case | Python convention; fewer typos |

**Automated checks:** unique IDs, no missing totals, no negative values, valid Yes/No values. The script stops if any check fails.

## Key observations from distributions
- **Tenure** is U-shaped: many brand-new customers (0–2 months) and many long-term customers (~72 months).
- **MonthlyCharges** has a large spike at ~$20 (likely phone-only plans) and a second group at $70–$105.
- **TotalCharges** is right-skewed: most customers have low totals, with a long tail of high spenders.

![Sanity check](figures/totalcharges_sanity_check.png)
![Distributions](figures/numeric_distributions.png)