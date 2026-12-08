import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

MIN_MONTHS = 4             # below this, no forecast at all
MIN_MONTHS_FOR_SARIMA = 8  # below this, only the moving average is used


def monthly_expenses(df: pd.DataFrame) -> pd.Series:
    """Total spent in each calendar month (positive numbers), one value per month."""
    expenses = df[df["amount"] < 0]
    totals = (-expenses["amount"]).groupby(expenses["date"].dt.to_period("M")).sum()
    totals.index = totals.index.to_timestamp()
    return totals.asfreq("MS", fill_value=0.0)


def moving_average_forecast(series: pd.Series, window: int = 3) -> float:
    """Baseline: next month = the average of the last few months."""
    return float(series.tail(window).mean())


def sarima_forecast(series: pd.Series) -> float:
    """
    A SARIMA model with the seasonal part switched off: it predicts from the
    previous month plus a long-run average. One year of data is too short to
    detect yearly seasonality (that needs at least two full years).
    """
    model = SARIMAX(
        series,
        order=(1, 0, 0),
        seasonal_order=(0, 0, 0, 0),
        trend="c",
        enforce_stationarity=False,
        enforce_invertibility=False,
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = model.fit(disp=False)
    return float(fit.forecast(1).iloc[0])


def backtest(series: pd.Series, forecaster, test_size: int) -> float:
    """
    Walk forward: for each of the last `test_size` months, forecast it using
    only the months before it, then compare with what really happened.
    Returns the MAE (average miss, in rupees).
    """
    errors = []
    for i in range(len(series) - test_size, len(series)):
        predicted = forecaster(series.iloc[:i])
        errors.append(abs(predicted - series.iloc[i]))
    return float(np.mean(errors))


def forecast_next_month(df: pd.DataFrame) -> dict:
    """Forecast next month's total spending and report how reliable it is."""
    series = monthly_expenses(df)
    n = len(series)
    if n < MIN_MONTHS:
        raise ValueError(
            f"Need at least {MIN_MONTHS} months of transactions to forecast, found {n}."
        )

    use_sarima = n >= MIN_MONTHS_FOR_SARIMA
    test_size = min(4, n - 6) if use_sarima else min(4, n - 3)

    ma_mae = backtest(series, moving_average_forecast, test_size)
    method, predicted, mae = "moving average", moving_average_forecast(series), ma_mae

    sarima_mae = None
    if use_sarima:
        try:
            sarima_mae = backtest(series, sarima_forecast, test_size)
            if sarima_mae < ma_mae:
                method, predicted, mae = "SARIMA", sarima_forecast(series), sarima_mae
        except Exception:
            sarima_mae = None  # SARIMA failed to fit: keep the moving average

    next_month = (series.index[-1] + pd.offsets.MonthBegin(1)).strftime("%Y-%m")
    return {
        "next_month": next_month,
        "predicted": round(predicted, 2),
        "lower": round(max(predicted - mae, 0.0), 2),
        "upper": round(predicted + mae, 2),
        "method": method,
        "typical_error": round(mae, 2),
        "moving_average_mae": round(ma_mae, 2),
        "sarima_mae": round(sarima_mae, 2) if sarima_mae is not None else None,
        "months_used": int(n),
    }
 