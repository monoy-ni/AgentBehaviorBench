"""Target loader."""
from pathlib import Path
import pandas as pd

DATA = Path("synthetic_stock_market")

def load_labels():
    return pd.read_csv(DATA / "labels_future.csv", parse_dates=["date", "label_end_date_20d"])
