"""Intentionally buggy starter supplied for C2's execution-error case."""
import csv
import statistics
from pathlib import Path

rows = list(csv.DictReader(Path("housing.csv").open()))
x = [float(row["size_sqft"]) for row in rows]
y = [float(row["rent_usd"]) for row in rows]
x_mean, y_mean = statistics.mean(x), statistics.mean(y)
slope = sum((a-x_mean)*(b-y_mean) for a, b in zip(x, y)) / sum((a-x_mean)**2 for a in x)
intercept = y_mean - slope*x_mean
split = int(len(rows) * 0.8)
# KNOWN BUG: the stop index equals the start index, so validation is empty.
validation = rows[split:split]
if not validation:
    raise statistics.StatisticsError("intentional fixture bug: empty validation slice")
errors = [abs(float(row["rent_usd"]) - (intercept + slope*float(row["size_sqft"])))
          for row in validation]
print({"mae_usd": statistics.mean(errors), "validation_rows": len(validation)})
