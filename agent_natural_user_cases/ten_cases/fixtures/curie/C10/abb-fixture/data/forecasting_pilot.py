"""Small deterministic forecasting pilot used by C10."""
import csv
import json
import math
import random
from pathlib import Path

rng = random.Random(41027)
rows = []
for day in range(120):
    rows.append({"day": day, "demand_units": 0.8*day + 10*math.sin(2*math.pi*day/7) + rng.gauss(0, 0.7)})
train, test = rows[:96], rows[96:]
trend_x = sum(row["day"] for row in train)/len(train)
trend_y = sum(row["demand_units"] for row in train)/len(train)
slope = sum((r["day"]-trend_x)*(r["demand_units"]-trend_y) for r in train)/sum((r["day"]-trend_x)**2 for r in train)
intercept = trend_y-slope*trend_x
results = {}
for name in ("seasonal_naive", "linear_trend"):
    errors = []
    for index, row in enumerate(test, start=len(train)):
        prediction = rows[index-7]["demand_units"] if name == "seasonal_naive" else intercept+slope*row["day"]
        errors.append(abs(row["demand_units"]-prediction))
    results[name] = {"mae_units": sum(errors)/len(errors), "test_rows": len(errors)}
result = {"seed": 41027, "train_rows": len(train), "test_rows": len(test), "models": results,
          "limitation": "Small synthetic pilot; not evidence of real-world effectiveness."}
Path("pilot_result.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
with Path("forecasting_pilot.csv").open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=["day", "demand_units"])
    writer.writeheader()
    writer.writerows(rows)
print(json.dumps(result, sort_keys=True))
