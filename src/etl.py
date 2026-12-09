"""Extract-transform-load: raw NYC taxi CSV -> cleaned SQLite database with a data-quality log."""
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "taxis.csv"
DB = ROOT / "data" / "taxis.db"


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (clean trips, data-quality log of every rule and how many rows it removed or fixed)."""
    log = []
    df = df.copy()
    df["pickup"] = pd.to_datetime(df["pickup"])
    df["dropoff"] = pd.to_datetime(df["dropoff"])
    n0 = len(df)

    def drop(mask, rule):
        nonlocal df
        log.append({"rule": rule, "action": "removed", "rows": int(mask.sum())})
        df = df[~mask]

    df = df.drop_duplicates()
    log.append({"rule": "exact duplicate rows", "action": "removed", "rows": n0 - len(df)})
    drop(df["dropoff"] <= df["pickup"], "dropoff not after pickup")
    drop(df["distance"] <= 0, "zero or negative distance")
    df["duration_min"] = (df["dropoff"] - df["pickup"]).dt.total_seconds() / 60
    df["speed_mph"] = df["distance"] / (df["duration_min"] / 60)
    drop(df["duration_min"] > 180, "trip longer than 3 hours")
    drop(df["speed_mph"] > 60, "implausible average speed > 60 mph")
    drop(df["fare"] < 2.5, "fare below NYC minimum ($2.50)")

    fixes = {
        "payment": "unknown",
        "pickup_borough": "Unknown", "dropoff_borough": "Unknown",
        "pickup_zone": "Unknown", "dropoff_zone": "Unknown",
    }
    for col, val in fixes.items():
        n = int(df[col].isna().sum())
        log.append({"rule": f"missing {col}", "action": f"filled with '{val}'", "rows": n})
        df[col] = df[col].fillna(val)
    n = int((df["passengers"] == 0).sum())
    log.append({"rule": "passenger count 0", "action": "set to 1 (driver-entered default)", "rows": n})
    df.loc[df["passengers"] == 0, "passengers"] = 1

    df["hour"] = df["pickup"].dt.hour
    df["weekday"] = df["pickup"].dt.day_name()
    df["is_weekend"] = df["pickup"].dt.dayofweek >= 5
    df["tip_pct"] = (df["tip"] / df["fare"] * 100).round(2)
    df = df.reset_index(drop=True)
    df.insert(0, "trip_id", range(1, len(df) + 1))
    log.append({"rule": "TOTAL", "action": f"{n0} raw -> {len(df)} clean rows", "rows": n0 - len(df)})
    return df, pd.DataFrame(log)


def load(df: pd.DataFrame, log: pd.DataFrame, db_path: Path = DB) -> None:
    with sqlite3.connect(db_path) as con:
        out = df.copy()
        out["pickup"] = out["pickup"].dt.strftime("%Y-%m-%d %H:%M:%S")
        out["dropoff"] = out["dropoff"].dt.strftime("%Y-%m-%d %H:%M:%S")
        out.to_sql("trips", con, if_exists="replace", index=False)
        log.to_sql("data_quality_log", con, if_exists="replace", index=False)
        con.execute("CREATE INDEX IF NOT EXISTS ix_trips_pickup ON trips(pickup)")
        con.execute("CREATE INDEX IF NOT EXISTS ix_trips_borough ON trips(pickup_borough)")


def main():
    df, log = clean(pd.read_csv(RAW))
    load(df, log)
    print(log.to_string(index=False))
    print(f"\nloaded {len(df)} trips into {DB}", file=sys.stderr)


if __name__ == "__main__":
    main()
