"""Fundamentals attachment."""
from pathlib import Path
import pandas as pd

DATA = Path("synthetic_stock_market")

def attach_fundamentals(prices):
    fundamentals = pd.read_csv(
        DATA / "fundamentals.csv", parse_dates=["report_date", "available_date"]
    )
    return prices.merge(
        fundamentals[["symbol", "report_date", "available_date", "revenue_quarter"]],
        left_on=["symbol", "date"],
        right_on=["symbol", "report_date"],
        how="left",
    )
