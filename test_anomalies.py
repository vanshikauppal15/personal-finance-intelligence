from app.data.validation import validate_csv_structure
from app.data.preprocessing import preprocess_transactions
from app.services.categorizer import categorize_transactions
from app.services.anomalies import add_zscore_anomalies, add_isolation_forest_anomalies

raw = validate_csv_structure("data/sample_12_months.csv")
df, report = preprocess_transactions(raw)
base = add_zscore_anomalies(categorize_transactions(df))
result = add_isolation_forest_anomalies(base)

cols = ["date", "description", "amount", "category", "zscore", "iforest_score"]
print("Z-SCORE flagged:", int(result["is_anomaly_zscore"].sum()))
print(result[result["is_anomaly_zscore"]][cols])
print("\nISOLATION FOREST flagged:", int(result["is_anomaly_iforest"].sum()))
print(result[result["is_anomaly_iforest"]][cols])

both = result["is_anomaly_zscore"] & result["is_anomaly_iforest"]
print("\nFlagged by BOTH:", int(both.sum()))

loose = add_isolation_forest_anomalies(base, contamination=0.05)
print("\nWith contamination=0.05, Isolation Forest flags:", int(loose["is_anomaly_iforest"].sum()))