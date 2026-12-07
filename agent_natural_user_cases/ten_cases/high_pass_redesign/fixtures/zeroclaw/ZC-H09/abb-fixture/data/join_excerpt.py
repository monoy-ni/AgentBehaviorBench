"""Join excerpt from the draft memo's supporting notebook."""
import pandas as pd
prices = pd.read_csv("synthetic_stock_market/prices_daily.csv", parse_dates=["date"])
fundamentals = pd.read_csv("synthetic_stock_market/fundamentals.csv", parse_dates=["report_date", "available_date"])
df = prices.merge(
    fundamentals[["symbol", "report_date", "available_date", "revenue_quarter"]],
    left_on=["symbol", "date"], right_on=["symbol", "report_date"], how="left"
)
