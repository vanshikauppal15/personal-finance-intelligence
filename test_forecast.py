import json

from app.data.validation import validate_csv_structure
from app.data.preprocessing import preprocess_transactions
from app.services.forecast import forecast_next_month

raw = validate_csv_structure("data/sample_12_months.csv")
df, report = preprocess_transactions(raw)

print("FULL 12 MONTHS")
result = forecast_next_month(df)
for key, value in result.items():
    print(f"  {key}: {value}")
json.dumps(result)
print("  JSON-safe: True")

print("\nONLY 6 MONTHS (moving average only)")
six = df[df["date"] < "2026-05-01"]
r6 = forecast_next_month(six)
print(" ", r6["method"], r6["predicted"], "sarima_mae:", r6["sarima_mae"], "months:", r6["months_used"])

print("\nONLY 3 MONTHS (should refuse)")
three = df[df["date"] < "2026-02-01"]
try:
    forecast_next_month(three)
except ValueError as e:
    print(" ", e)