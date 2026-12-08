from app.data.validation import validate_csv_structure
from app.data.preprocessing import preprocess_transactions
from app.services.categorizer import categorize_transactions
from app.services.anomalies import detect_anomalies

raw = validate_csv_structure("data/sample_12_months.csv")
df, report = preprocess_transactions(raw)
result = detect_anomalies(categorize_transactions(df))

print("Total anomalies:", int(result["is_anomaly"].sum()))
print(result["flagged_by"].value_counts())

flagged = result[result["is_anomaly"]]
for _, row in flagged.iterrows():
    print(f"{row['date'].date()}  {row['description']:<22} {row['flagged_by']:<17} {row['reason']}")