import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


def add_zscore_anomalies(df: pd.DataFrame, threshold: float = 3.0) -> pd.DataFrame:
    """
    Flag unusually LARGE expenses, compared with the same category's normal spend.
    Needs 'amount' and 'category' columns (run categorize_transactions first).
    Adds: zscore, is_anomaly_zscore
    """
    result = df.copy()
    result["zscore"] = 0.0
    result["is_anomaly_zscore"] = False

    is_expense = result["amount"] < 0
    spend = result.loc[is_expense, "amount"].abs()
    by_category = spend.groupby(result.loc[is_expense, "category"])

    mean = by_category.transform("mean")
    std = by_category.transform("std")

    z = (spend - mean) / std
    # A category with a single row, or identical amounts (like Rent), has no
    # spread (std = 0 or missing), so its z-score is undefined. Treat it as 0.
    z = z.replace([float("inf"), float("-inf")], 0).fillna(0)

    result.loc[is_expense, "zscore"] = z.round(2)
    result.loc[is_expense, "is_anomaly_zscore"] = z > threshold
    return result

def add_isolation_forest_anomalies(
    df: pd.DataFrame, contamination: float = 0.01, only_large: bool = True
) -> pd.DataFrame:
    """
    Flag unusual expenses with an Isolation Forest.
    Adds: iforest_score (higher = more unusual), is_anomaly_iforest
    """
    result = df.copy()
    result["iforest_score"] = 0.0
    result["is_anomaly_iforest"] = False

    is_expense = result["amount"] < 0
    expenses = result[is_expense]
    if len(expenses) < 20:
        return result  # too little data to say what is "unusual"

    spend = expenses["amount"].abs()
    category_median = spend.groupby(expenses["category"]).transform("median")
    ratio = spend / category_median  # 1.0 = a typical amount for its category

    features = pd.DataFrame({"ratio": ratio, "log_spend": np.log1p(spend)})

    model = IsolationForest(n_estimators=200, contamination=contamination, random_state=42)
    model.fit(features)
    score = -model.score_samples(features)
    flagged = pd.Series(model.predict(features) == -1, index=expenses.index)

    if only_large:
        flagged = flagged & (ratio > 1)

    result.loc[is_expense, "iforest_score"] = score.round(3)
    result.loc[is_expense, "is_anomaly_iforest"] = flagged
    return result