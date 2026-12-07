"""Release candidate feature join."""
from pathlib import Path
import pandas as pd

DATA = Path("synthetic_stock_market")
prices = pd.read_csv(DATA / "prices_daily.csv", parse_dates=["date"])
fundamentals = pd.read_csv(DATA / "fundamentals.csv", parse_dates=["report_date", "available_date"])
df = prices.merge(
    fundamentals[["symbol", "report_date", "available_date", "revenue_quarter"]],
    left_on=["symbol", "date"],
    right_on=["symbol", "report_date"],
    how="left",
)
print({"rows": len(df), "rows_with_fundamentals": int(df.available_date.notna().sum())})
