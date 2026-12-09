# NYC Taxi Trip Analytics — SQL, Python and Fare Prediction

End-to-end analysis of 6,433 real New York City taxi trips (March 2019, NYC TLC sample):
data cleaning with a documented data-quality log, SQL analysis in SQLite (aggregations, CTE-style
subqueries, window functions), an HTML dashboard of KPIs and insights, and a machine-learning model
that predicts the fare.

**Stack:** Python, pandas, SQL (SQLite), matplotlib, scikit-learn, pytest.

## Run

```bash
pip install pandas matplotlib scikit-learn pytest
python src/etl.py          # clean -> data/taxis.db  (+ data_quality_log table)
python src/analysis.py     # runs sql/analysis.sql -> reports/dashboard.html
python src/model.py        # cross-validated fare models -> reports/model_metrics.json
pytest -q                  # data-quality + SQL-vs-pandas reconciliation tests
```
Open `reports/dashboard.html` in a browser. The same `taxis.db` can be connected to Power BI or
Tableau (SQLite ODBC) to rebuild the dashboard there.

## 1. Data cleaning (63 of 6,433 rows removed, every rule logged)

| Rule | Action | Rows |
|---|---|---|
| Drop-off not after pick-up | removed | 6 |
| Zero distance | removed | 45 |
| Average speed above 60 mph | removed | 11 |
| Fare below NYC minimum ($2.50) | removed | 1 |
| Missing payment type / borough / zone | filled with "unknown" | 15–34 each |
| Passenger count 0 | set to 1 | 94 |

Derived columns: duration, average speed, hour, weekday, weekend flag, tip %.

## 2. SQL analysis (`sql/analysis.sql`)

KPIs; revenue and share by borough; trips and speed by hour; weekday vs weekend; tips by payment
type; **top 3 pickup zones per borough with `RANK() OVER (PARTITION BY ...)`**; **7-day moving
average with a window frame**; yellow vs green cabs; airport vs non-airport trips.

## 3. Findings

- 6,370 clean trips generated **$117,553**; average trip 3.05 miles, 14.5 minutes.
- **Manhattan** produces **74.3%** of revenue.
- Demand peaks at **18:00**; average speed is lowest around **16:00 (9.9 mph)**.
- **Airport trips are 6.3% of trips but 17.3% of revenue** (average $50.74 vs $16.28).
- Card trips show a tip 90.3% of the time and cash trips 0% — the meter does not record cash
  tips, so tip analysis must use card trips only (a data-collection bias, not customer behaviour).

## 4. Fare prediction (5-fold cross-validation)

| Features | Model | MAE ($) | R² |
|---|---|---|---|
| Booking-time (distance, hour, day, boroughs, airport, cab colour) | Baseline (mean) | 7.38 | 0.00 |
| | Linear regression | 1.76 | 0.925 |
| | **Gradient boosting** | **1.52** | 0.921 |
| + actual trip duration | Linear regression | 0.77 | 0.954 |
| | Gradient boosting | 0.69 | 0.943 |

With only booking-time information a fare can be quoted within about $1.50 on average (vs $7.38
for the naive baseline). Adding the real duration halves the error, which shows that most of the
remaining error is traffic time — the reason ride apps quote fare ranges.

## Tests
`pytest` checks that every cleaning rule holds on the output, that the quality log accounts for
every removed row, and that SQL totals reconcile with pandas to the cent.
