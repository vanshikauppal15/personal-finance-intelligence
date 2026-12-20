import pandas as pd

TOP_PAYEES = 8  # how many payees to list before summing up "and N more"


def extract_payee(description: str) -> str:
    """
    Pull a readable name out of a bank narration.
    UPI/DR/635055947224/Swiggy L/UTIB/swiggyupi@axb/Pa  ->  Swiggy L
    """
    text = " ".join(str(description).split())
    parts = [part.strip() for part in text.split("/")]
    if len(parts) >= 4 and parts[0].upper() == "UPI" and parts[3]:
        return parts[3]
    # Other kinds of narration: drop the long reference numbers and keep the words
    readable = [part for part in parts if part and not part.isdigit()]
    return (" ".join(readable) or text)[:40]


def summarise_payees(rows: pd.DataFrame) -> dict:
    """
    Group transactions by who they went to (or came from), biggest total first.
    Needs 'description' and 'amount'. Amounts are added up as positive rupees.
    """
    if rows.empty:
        return {"payments": 0, "total": 0.0, "payees": [], "more_payees": 0, "more_total": 0.0}

    table = pd.DataFrame({
        "payee": rows["description"].map(extract_payee),
        "amount": rows["amount"].abs(),
    })
    table["key"] = table["payee"].str.casefold()  # "Swiggy L" and "SWIGGY L" are one payee

    grouped = (
        table.groupby("key")
        .agg(
            payee=("payee", lambda names: names.value_counts().index[0]),
            times=("amount", "size"),
            total=("amount", "sum"),
        )
        .sort_values("total", ascending=False)
    )
    top = grouped.head(TOP_PAYEES)
    rest = grouped.iloc[TOP_PAYEES:]

    return {
        "payments": int(len(table)),
        "total": round(float(table["amount"].sum()), 2),
        "payees": [
            {"payee": row.payee, "times": int(row.times), "total": round(float(row.total), 2)}
            for row in top.itertuples()
        ],
        "more_payees": int(len(rest)),
        "more_total": round(float(rest["total"].sum()), 2),
    }