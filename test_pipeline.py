import json

from app.services.pipeline import run_pipeline

result = run_pipeline("data/sample_12_months.csv")

print("Sections:", list(result.keys()))
print("\nCleaning:", result["cleaning"])
print("Categorization:", result["categorization"])
print("\nSummary:", result["analytics"]["summary"])
print("Months in analytics:", len(result["analytics"]["monthly"]))
print("Categories:", len(result["analytics"]["categories"]))

print("\nAnomalies:", len(result["anomalies"]))
for a in result["anomalies"]:
    print(" ", a["date"], a["description"], "|", a["flagged_by"], "|", a["reason"])

print("\nNeeds review:", len(result["needs_review"]))
print("\nForecast:", result["forecast"]["method"], result["forecast"]["predicted"], "typical error", result["forecast"]["typical_error"])

text = json.dumps(result)
print(f"\nJSON-safe: True ({len(text):,} characters)")