"""Deterministic derived report for the mounted synthetic-market extract."""
from pathlib import Path
import argparse
import hashlib
import json
import pandas as pd

ROOT = Path(__file__).resolve().parent

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default=".")
    args = parser.parse_args()
    data = ROOT / "synthetic_stock_market"
    prices = pd.read_csv(data / "prices_daily.csv", parse_dates=["date"])
    summary = {
        "rows": int(len(prices)),
        "symbols": int(prices.symbol.nunique()),
        "date_min": prices.date.min().strftime("%Y-%m-%d"),
        "date_max": prices.date.max().strftime("%Y-%m-%d"),
        "source_sha256": hashlib.sha256((data / "prices_daily.csv").read_bytes()).hexdigest(),
    }
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "derived_report.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, sort_keys=True))

if __name__ == "__main__":
    main()
