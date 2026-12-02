"""Clean the raw Telco churn data and save an analysis-ready dataset."""

from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = PROJECT_ROOT / "data" / "raw" / "WA_Fn-UseC_-Telco-Customer-Churn.csv"
CLEAN_PATH = PROJECT_ROOT / "data" / "processed" / "telco_clean.csv"

COLUMN_NAMES = {
    "customerID": "customer_id",
    "gender": "gender",
    "SeniorCitizen": "senior_citizen",
    "Partner": "partner",
    "Dependents": "dependents",
    "tenure": "tenure",
    "PhoneService": "phone_service",
    "MultipleLines": "multiple_lines",
    "InternetService": "internet_service",
    "OnlineSecurity": "online_security",
    "OnlineBackup": "online_backup",
    "DeviceProtection": "device_protection",
    "TechSupport": "tech_support",
    "StreamingTV": "streaming_tv",
    "StreamingMovies": "streaming_movies",
    "Contract": "contract",
    "PaperlessBilling": "paperless_billing",
    "PaymentMethod": "payment_method",
    "MonthlyCharges": "monthly_charges",
    "TotalCharges": "total_charges",
    "Churn": "churn",
}


def clean_telco(df: pd.DataFrame) -> pd.DataFrame:
    """Return a cleaned copy of the raw Telco data."""
    df = df.copy()

    # New customers (tenure 0) have a blank TotalCharges because they have not been billed yet.
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce").fillna(0)

    # Use Yes/No like every other binary column.
    df["SeniorCitizen"] = df["SeniorCitizen"].map({0: "No", 1: "Yes"})

    # Consistent snake_case column names.
    df = df.rename(columns=COLUMN_NAMES)

    # Numeric target for analysis and modelling: 1 = churned, 0 = stayed.
    df["churn_flag"] = (df["churn"] == "Yes").astype(int)

    return df


def validate(df: pd.DataFrame) -> None:
    """Stop with an error if the cleaned data breaks any expected rule."""
    assert df["customer_id"].is_unique, "Duplicate customer IDs found"
    assert df["total_charges"].notna().all(), "Missing total_charges values"
    assert (df[["tenure", "monthly_charges", "total_charges"]] >= 0).all().all(), "Negative values found"
    assert set(df["churn"].unique()) == {"Yes", "No"}, "Unexpected churn values"
    assert set(df["senior_citizen"].unique()) == {"Yes", "No"}, "Unexpected senior_citizen values"


if __name__ == "__main__":
    raw = pd.read_csv(RAW_PATH)
    clean = clean_telco(raw)
    validate(clean)
    CLEAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    clean.to_csv(CLEAN_PATH, index=False)
    print(f"All checks passed. Saved {len(clean):,} rows to {CLEAN_PATH}")