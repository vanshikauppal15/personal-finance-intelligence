import pandas as pd


def _money(value) -> float:
    """A plain Python float rounded to 2 decimals (safe to send as JSON)."""
    return round(float(value), 2)


def overall_summary(df: pd.DataFrame) -> dict:
    """Headline numbers: income, expenses, savings, savings rate, average expense."""
    if df.empty:
        raise ValueError("No transactions to analyse.")

    income = df.loc[df["amount"] > 0, "amount"].sum()
    expenses = -df.loc[df["amount"] < 0, "amount"].sum()
    savings = income - expenses
    expense_rows = df[df["amount"] < 0]

    return {
        "transaction_count": int(len(df)),
        "total_income": _money(income),
        "total_expenses": _money(expenses),
        "savings": _money(savings),
        "savings_rate": round(float(savings / income * 100), 1) if income > 0 else None,
        "average_expense": _money(-expense_rows["amount"].mean()) if len(expense_rows) else 0.0,
        "date_from": str(df["date"].min().date()),
        "date_to": str(df["date"].max().date()),
    }


def monthly_summary(df: pd.DataFrame) -> list:
    """One row per month, with the change in spending versus the month before."""
    months = df["date"].dt.to_period("M").astype(str)
    income = df["amount"].where(df["amount"] > 0, 0).groupby(months).sum()
    expenses = (-df["amount"]).where(df["amount"] < 0, 0).groupby(months).sum()

    rows = []
    previous = None
    for month in sorted(income.index):
        spent = float(expenses[month])
        change = None
        if previous:  # skip the first month, and avoid dividing by zero
            change = round((spent - previous) / previous * 100, 1)
        rows.append({
            "month": month,
            "income": _money(income[month]),
            "expenses": _money(spent),
            "savings": _money(income[month] - spent),
            "expense_change_pct": change,
        })
        previous = spent
    return rows


def category_spending(df: pd.DataFrame) -> list:
    """Total spent per category, biggest first, with each category's share."""
    expenses = df[df["amount"] < 0]
    totals = (-expenses["amount"]).groupby(expenses["category"]).sum()
    totals = totals.sort_values(ascending=False)
    grand_total = totals.sum()

    return [
        {
            "category": category,
            "amount": _money(total),
            "share_pct": round(float(total / grand_total * 100), 1),
        }
        for category, total in totals.items()
    ]


def largest_expenses(df: pd.DataFrame, n: int = 5) -> list:
    """The n biggest single expenses."""
    biggest = df[df["amount"] < 0].nsmallest(n, "amount")
    return [
        {
            "date": str(row["date"].date()),
            "description": row["description"],
            "amount": _money(-row["amount"]),
            "category": row["category"],
        }
        for _, row in biggest.iterrows()
    ]


def compute_analytics(df: pd.DataFrame) -> dict:
    """Everything the dashboard needs, in one dictionary."""
    return {
        "summary": overall_summary(df),
        "monthly": monthly_summary(df),
        "categories": category_spending(df),
        "largest_expenses": largest_expenses(df),
    }