from app.data.validation import validate_csv_structure
from app.data.preprocessing import preprocess_transactions

# A bank export with account details above the table, a trailing comma on every
# row, "Dr Amount" / "Cr Amount" columns, and printed notes below the table.
raw = validate_csv_structure("data/pnb_style_test.csv")
df, report = preprocess_transactions(raw)

print(report)
print(df[["date", "description", "amount"]].to_string(index=False))

assert report == {"total_rows_after_cleaning": 10, "rows_dropped": 0}, report
assert df["date"].min().strftime("%Y-%m-%d") == "2026-10-02"
assert df["date"].max().strftime("%Y-%m-%d") == "2026-12-28"
assert df.loc[df["description"].str.contains("SALARY"), "amount"].iloc[0] == 50000.0
assert df.loc[df["description"].str.contains("Swiggy"), "amount"].iloc[0] == -250.0
assert round(df["amount"].sum(), 2) == round(50000 + 1200 + 300 - 250 - 180.5 - 420 - 1850.75 - 499 - 95 - 599, 2)
print("\nbank format test: PASSED")