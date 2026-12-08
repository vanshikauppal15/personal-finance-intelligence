import json

from app.data.validation import validate_csv_structure
from app.data.preprocessing import preprocess_transactions
from app.services.categorizer import categorize_transactions
from app.services.analytics import compute_analytics

raw = validate_csv_structure("data/sample_12_months.csv")
df, report = preprocess_transactions(raw)
result = compute_analytics(categorize_transactions(df))

print("SUMMARY")
for key, value in result["summary"].items():
    print(f"  {key}: {value}")

print("\nFIRST 3 MONTHS")
for row in result["monthly"][:3]:
    print(" ", row)

print("\nTOP 3 CATEGORIES")
for row in result["categories"][:3]:
    print(" ", row)

print("\nLARGEST EXPENSES")
for row in result["largest_expenses"]:
    print(" ", row)

json.dumps(result)  # raises an error if anything is not JSON-safe
print("\nJSON-safe: True")