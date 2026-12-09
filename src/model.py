"""Fare prediction: compares a baseline, linear regression and gradient boosting with 5-fold cross-validation.

Two feature sets are evaluated:
  * booking-time  - what an app knows before the ride (distance estimate, hour, day, zones): used for fare quotes
  * post-trip     - adds actual duration: shows how much traffic/time explains the remaining error
"""
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import KFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "taxis.db"

CATEGORICAL = ["color", "pickup_borough", "dropoff_borough", "weekday"]
BOOKING = ["distance", "hour", "is_weekend", "airport"] + CATEGORICAL
POST_TRIP = BOOKING + ["duration_min"]


def load(db: Path = DB) -> pd.DataFrame:
    with sqlite3.connect(db) as con:
        df = pd.read_sql_query("SELECT * FROM trips", con)
    df["airport"] = (df["pickup_zone"].str.contains("Airport") | df["dropoff_zone"].str.contains("Airport")).astype(int)
    return df


def models(features):
    cats = [c for c in features if c in CATEGORICAL]
    pre = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), cats)], remainder="passthrough")
    return {
        "baseline (mean fare)": DummyRegressor(),
        "linear regression": Pipeline([("pre", pre), ("m", LinearRegression())]),
        "gradient boosting": Pipeline([("pre", pre), ("m", HistGradientBoostingRegressor(random_state=0))]),
    }


def evaluate(df: pd.DataFrame) -> list[dict]:
    y = df["fare"]
    cv = KFold(n_splits=5, shuffle=True, random_state=42)
    rows = []
    for fs_name, feats in [("booking-time", BOOKING), ("post-trip", POST_TRIP)]:
        for name, model in models(feats).items():
            s = cross_validate(model, df[feats], y, cv=cv, scoring=("neg_mean_absolute_error", "r2"))
            rows.append({"features": fs_name, "model": name,
                         "MAE_usd": round(float(-np.mean(s["test_neg_mean_absolute_error"])), 2),
                         "R2": round(float(np.mean(s["test_r2"])), 3)})
    return rows


def main():
    rows = evaluate(load())
    print(pd.DataFrame(rows).to_string(index=False))
    out = ROOT / "reports" / "model_metrics.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rows, indent=2))
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
