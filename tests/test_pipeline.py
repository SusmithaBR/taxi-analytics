"""Data-quality and reconciliation tests: the cleaned data obeys its rules and SQL results match pandas."""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import analysis  # noqa: E402
import etl  # noqa: E402


@pytest.fixture(scope="module")
def cleaned(tmp_path_factory):
    df, log = etl.clean(pd.read_csv(etl.RAW))
    db = tmp_path_factory.mktemp("db") / "t.db"
    etl.load(df, log, db)
    return df, log, db


def test_quality_rules_hold(cleaned):
    df, _, _ = cleaned
    assert (df["distance"] > 0).all()
    assert (df["dropoff"] > df["pickup"]).all()
    assert (df["speed_mph"] <= 60).all() and (df["duration_min"] <= 180).all()
    assert (df["fare"] >= 2.5).all() and (df["passengers"] >= 1).all()
    assert not df[["payment", "pickup_borough", "dropoff_borough"]].isna().any().any()
    assert df["trip_id"].is_unique


def test_quality_log_accounts_for_every_removed_row(cleaned):
    df, log, _ = cleaned
    raw = len(pd.read_csv(etl.RAW))
    removed = log[(log["action"] == "removed")]["rows"].sum()
    assert raw - removed == len(df)


def test_sql_reconciles_with_pandas(cleaned):
    df, _, db = cleaned
    r = analysis.run_all(db)
    assert r["kpis"].iloc[0]["trips"] == len(df)
    assert r["kpis"].iloc[0]["revenue"] == pytest.approx(df["total"].sum(), abs=0.01)
    assert r["revenue_by_borough"]["revenue"].sum() == pytest.approx(df["total"].sum(), abs=0.05)
    assert r["revenue_by_borough"]["revenue_share_pct"].sum() == pytest.approx(100, abs=0.3)
    assert r["trips_by_hour"]["trips"].sum() == len(df)


def test_window_function_ranks(cleaned):
    _, _, db = cleaned
    top = analysis.run_all(db)["top_pickup_zones_per_borough"]
    assert top["rank_in_borough"].max() <= 3
    for _, g in top.groupby("borough"):
        assert list(g["trips"]) == sorted(g["trips"], reverse=True)


def test_every_query_parses_and_returns_rows(cleaned):
    _, _, db = cleaned
    for name, frame in analysis.run_all(db).items():
        assert len(frame) > 0, name
