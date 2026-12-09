"""Runs the SQL in sql/analysis.sql, draws charts and writes a self-contained HTML dashboard."""
import base64
import io
import re
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "taxis.db"
SQL = ROOT / "sql" / "analysis.sql"
OUT = ROOT / "reports"
BLUE, GREY = "#2563eb", "#94a3b8"


def load_queries(path: Path = SQL) -> dict[str, str]:
    parts = re.split(r"^-- name: (\w+)\s*$", path.read_text(), flags=re.M)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


def run_all(db: Path = DB) -> dict[str, pd.DataFrame]:
    with sqlite3.connect(db) as con:
        return {name: pd.read_sql_query(q, con) for name, q in load_queries().items()}


def fig_to_img(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def style(ax, title):
    ax.set_title(title, loc="left", fontsize=11, fontweight="bold")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", alpha=0.25)


def charts(r: dict[str, pd.DataFrame]) -> dict[str, str]:
    imgs = {}
    h = r["trips_by_hour"]
    fig, ax = plt.subplots(figsize=(7, 3))
    ax.bar(h["hour"], h["trips"], color=BLUE)
    ax.set_xlabel("Pickup hour")
    style(ax, "Trips by hour of day")
    imgs["hour"] = fig_to_img(fig)

    d = r["daily_trend"]
    fig, ax = plt.subplots(figsize=(7, 3))
    ax.plot(pd.to_datetime(d["day"]), d["trips"], color=GREY, lw=1, label="daily")
    ax.plot(pd.to_datetime(d["day"]), d["trips_7day_avg"], color=BLUE, lw=2.2, label="7-day average")
    ax.legend(frameon=False)
    fig.autofmt_xdate()
    style(ax, "Daily trips, March 2019")
    imgs["trend"] = fig_to_img(fig)

    b = r["revenue_by_borough"]
    fig, ax = plt.subplots(figsize=(7, 3))
    ax.barh(b["borough"][::-1], b["revenue"][::-1], color=BLUE)
    ax.set_xlabel("Revenue ($)")
    style(ax, "Revenue by pickup borough")
    imgs["borough"] = fig_to_img(fig)
    return imgs


def insights(r) -> list[str]:
    k = r["kpis"].iloc[0]
    b = r["revenue_by_borough"].iloc[0]
    h = r["trips_by_hour"]
    peak = h.loc[h["trips"].idxmax()]
    slow = h.loc[h["avg_speed_mph"].idxmin()]
    tp = r["tips_by_payment"].set_index("payment")
    air = r["airport_trips"].set_index("trip_type")
    air_share = 100 * air.loc["Airport", "revenue"] / air["revenue"].sum()
    air_trip_share = 100 * air.loc["Airport", "trips"] / air["trips"].sum()
    return [
        f"{int(k.trips):,} trips generated ${k.revenue:,.0f}; the average trip was {k.avg_miles} miles and {k.avg_minutes} minutes.",
        f"{b.borough} accounts for {b.revenue_share_pct}% of revenue.",
        f"Demand peaks at {int(peak.hour)}:00 ({int(peak.trips)} trips); traffic is slowest around {int(slow.hour)}:00 "
        f"at {slow.avg_speed_mph} mph.",
        f"Airport trips are {air_trip_share:.1f}% of trips but {air_share:.1f}% of revenue "
        f"(avg ${air.loc['Airport', 'avg_total']} vs ${air.loc['Non-airport', 'avg_total']}).",
        f"Card trips record a tip {tp.loc['credit card', 'pct_trips_with_tip']}% of the time vs "
        f"{tp.loc['cash', 'pct_trips_with_tip']}% for cash - cash tips are not captured by the meter, so tip "
        f"analysis should use card trips only.",
    ]


def html(r, imgs, notes) -> str:
    k = r["kpis"].iloc[0]
    cards = "".join(f'<div class="card"><div class="v">{v}</div><div class="l">{lab}</div></div>' for lab, v in [
        ("Trips", f"{int(k.trips):,}"), ("Revenue", f"${k.revenue:,.0f}"), ("Avg fare", f"${k.avg_fare}"),
        ("Avg distance", f"{k.avg_miles} mi"), ("Avg duration", f"{k.avg_minutes} min")])
    tables = "".join(f"<h3>{n.replace('_', ' ').title()}</h3>{r[n].to_html(index=False, border=0)}"
                     for n in ["revenue_by_borough", "tips_by_payment", "yellow_vs_green", "top_pickup_zones_per_borough"])
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>NYC Taxi Trip Analytics</title>
<style>body{{font-family:system-ui,sans-serif;max-width:1000px;margin:24px auto;color:#0f172a;padding:0 16px}}
.cards{{display:flex;gap:12px;flex-wrap:wrap}}.card{{flex:1;min-width:150px;border:1px solid #e2e8f0;border-radius:10px;padding:14px}}
.v{{font-size:24px;font-weight:700}}.l{{color:#64748b;font-size:13px}}img{{max-width:100%}}
table{{border-collapse:collapse;margin-bottom:12px;font-size:13px}}td,th{{padding:4px 10px;border-bottom:1px solid #e2e8f0;text-align:left}}
li{{margin:6px 0}}</style></head><body>
<h1>NYC Taxi Trip Analytics — March 2019</h1>
<p style="color:#64748b">Source: NYC TLC trip sample (seaborn-data). Cleaned with documented data-quality rules; queries in sql/analysis.sql.</p>
<div class="cards">{cards}</div><h2>Key insights</h2><ul>{''.join(f'<li>{n}</li>' for n in notes)}</ul>
<img src="{imgs['trend']}"><img src="{imgs['hour']}"><img src="{imgs['borough']}">
<h2>Detail tables</h2>{tables}</body></html>"""


def main():
    r = run_all()
    OUT.mkdir(exist_ok=True)
    notes = insights(r)
    (OUT / "dashboard.html").write_text(html(r, charts(r), notes))
    for n in notes:
        print("-", n)
    print(f"\nwrote {OUT / 'dashboard.html'}")


if __name__ == "__main__":
    main()
