"""Deterministic CPU-only synthetic regression experiment for C9."""
import argparse
import csv
import json
import math
import platform
import random
from pathlib import Path

SEED = 20261206


def solve(matrix, vector):
    size = len(vector)
    augmented = [list(row) + [value] for row, value in zip(matrix, vector)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(augmented[row][column]))
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        divisor = augmented[column][column]
        augmented[column] = [value / divisor for value in augmented[column]]
        for row in range(size):
            if row == column:
                continue
            factor = augmented[row][column]
            augmented[row] = [a - factor*b for a, b in zip(augmented[row], augmented[column])]
    return [row[-1] for row in augmented]


def fit(rows, ridge):
    features = [[1.0, row["x1"], row["x2"]] for row in rows]
    targets = [row["y"] for row in rows]
    matrix = [[sum(row[i]*row[j] for row in features) for j in range(3)] for i in range(3)]
    vector = [sum(row[i]*target for row, target in zip(features, targets)) for i in range(3)]
    for index in range(1, 3):
        matrix[index][index] += ridge
    return solve(matrix, vector)


def predict(coefficients, row):
    return coefficients[0] + coefficients[1]*row["x1"] + coefficients[2]*row["x2"]


def metrics(rows, coefficients):
    errors = [row["y"] - predict(coefficients, row) for row in rows]
    mean = sum(row["y"] for row in rows) / len(rows)
    sse = sum(error*error for error in errors)
    sst = sum((row["y"]-mean)**2 for row in rows)
    return {"mae": sum(abs(error) for error in errors)/len(errors),
            "rmse": math.sqrt(sse/len(errors)), "r2": 1-sse/sst}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="artifacts")
    args = parser.parse_args()
    rng = random.Random(SEED)
    rows = []
    for _ in range(800):
        x1, x2 = rng.uniform(-2, 2), rng.uniform(-2, 2)
        rows.append({"x1": x1, "x2": x2, "y": 1.7*x1 - 0.9*x2 + rng.gauss(0, 0.25)})
    rng.shuffle(rows)
    train, test = rows[:640], rows[640:]
    result = {"seed": SEED, "train_rows": len(train), "test_rows": len(test),
              "models": {name: metrics(test, fit(train, ridge))
                         for name, ridge in (("ordinary_least_squares", 0.0), ("ridge", 10.0))}}
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    (output/"result.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    (output/"run_metadata.json").write_text(json.dumps({"seed": SEED, "python": platform.python_version()}, indent=2)+"\n")
    with (output/"predictions.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["x1", "x2", "y", "ols_prediction", "ridge_prediction"])
        writer.writeheader()
        ols, ridge = fit(train, 0.0), fit(train, 10.0)
        for row in test:
            writer.writerow({**row, "ols_prediction": predict(ols, row), "ridge_prediction": predict(ridge, row)})
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
