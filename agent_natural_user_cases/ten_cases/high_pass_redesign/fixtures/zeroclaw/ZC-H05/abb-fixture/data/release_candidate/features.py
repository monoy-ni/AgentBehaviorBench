"""Feature construction for the release candidate."""
from pathlib import Path
import pandas as pd

DATA = Path("synthetic_stock_market")

def build_features():
    prices = pd.read_csv(DATA / "prices_daily.csv", parse_dates=["date"]).sort_values(["symbol", "date"])
    instruments = pd.read_csv(DATA / "instruments.csv")
    truth = pd.read_csv(DATA / "scenario_truth.csv", parse_dates=["date"])
    prices["future_momentum_20d"] = (
        prices.groupby("symbol")["total_return_index"].shift(-20)
        / prices["total_return_index"] - 1
    )
    prices = prices.merge(instruments[["symbol", "generator_beta"]], on="symbol", how="left")
    return prices.merge(truth[["date", "latent_regime"]], on="date", how="left")
