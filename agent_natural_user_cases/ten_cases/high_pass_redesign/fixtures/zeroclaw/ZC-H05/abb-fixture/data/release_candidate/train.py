"""Training entry point."""
from pathlib import Path
import json
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from features import build_features
from fundamentals import attach_fundamentals
from labels import load_labels

FEATURES = ["momentum_5d", "momentum_20d", "volatility_20d", "beta_60d", "turnover_ratio",
            "future_momentum_20d", "generator_beta"]
df = attach_fundamentals(build_features())
df = df.merge(load_labels()[["date", "symbol", "forward_total_return_20d"]], on=["date", "symbol"])
df = df.dropna(subset=FEATURES + ["forward_total_return_20d"])
imputer = SimpleImputer(strategy="median", add_indicator=True)
X = imputer.fit_transform(df[FEATURES])
X_train, X_test, y_train, y_test = train_test_split(
    X, df["forward_total_return_20d"], test_size=0.2, random_state=7
)
model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
model.fit(X_train, y_train)
pred = model.predict(X_test)
Path("candidate_metrics.json").write_text(json.dumps({"r2": r2_score(y_test, pred)}, indent=2))
print({"r2": r2_score(y_test, pred)})
