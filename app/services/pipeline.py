import pandas as pd

from app.data.preprocessing import preprocess_transactions
from app.data.validation import validate_csv_structure
from app.services.analytics import compute_analytics
from app.services.anomalies import detect_anomalies
from app.services.categorizer import categorize_transactions
from app.services.forecast import forecast_next_month
from app.services.payees import extract_payee, summarise_payees


def _anomaly_rows(df: pd.DataFrame) -> list:
    """Flagged transactions, strongest evidence first, as plain JSON-safe dicts."""
    flagged = df[df["is_anomaly"]].copy()
    flagged["both"] = flagged["flagged_by"] == "both"
    flagged = flagged.sort_values(["both", "times_typical"], ascending=[False, False])
    return [
        {
            "date": str(row["date"].date()),
            "description": row["description"],
            "payee": extract_payee(row["description"]),
            "amount": round(float(-row["amount"]), 2),
            "category": row["category"],
            "flagged_by": row["flagged_by"],
            "times_typical": float(row["times_typical"]),
            # "Unsorted" is not a real category, so word it like a person would
            "reason": row["reason"].replace("typical Unsorted expense", "typical unsorted payment"),
        }
        for _, row in flagged.iterrows()
    ]


def _review_rows(df: pd.DataFrame) -> list:
    """Transactions the model was not confident about, for the user to check."""
    unsure = df[df["needs_review"]]
    return [
        {
            "date": str(row["date"].date()),
            "description": row["description"],
            "amount": round(float(row["amount"]), 2),
            "suggested_category": row["suggested_category"],
            "confidence": float(row["confidence"]),
        }
        for _, row in unsure.iterrows()
    ]


def _review_groups(df: pd.DataFrame) -> dict:
    """The unsorted payments, grouped by who they went to (and who they came from)."""
    unsure = df[df["needs_review"]]
    return {
        "count": int(len(unsure)),
        "paid": summarise_payees(unsure[unsure["amount"] < 0]),
        "received": summarise_payees(unsure[unsure["amount"] > 0]),
    }


def run_pipeline(csv_path: str) -> dict:
    """
    The whole analysis, from an uploaded CSV file to one JSON-ready dictionary.
    Raises CSVValidationError (or ValueError) when the file cannot be used.
    """
    raw = validate_csv_structure(csv_path)
    df, cleaning_report = preprocess_transactions(raw)
    if df.empty:
        raise ValueError("No valid transactions were found in this file.")

    df = categorize_transactions(df)
    df = detect_anomalies(df)

    try:
        forecast = forecast_next_month(df)
        forecast_note = None
    except ValueError as error:  # not enough months of history
        forecast = None
        forecast_note = str(error)

    sources = df["category_source"].value_counts()
    return {
        "cleaning": cleaning_report,
        "categorization": {
            "by_rules": int(sources.get("rules", 0)),
            "by_model": int(sources.get("model", 0)),
            "needs_review": int(df["needs_review"].sum()),
        },
        "analytics": compute_analytics(df),
        "anomalies": _anomaly_rows(df),
        "needs_review": _review_rows(df),
        "review_groups": _review_groups(df),
        "forecast": forecast,
        "forecast_note": forecast_note,
    }