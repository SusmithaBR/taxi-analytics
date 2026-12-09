-- name: kpis
SELECT COUNT(*) AS trips,
       ROUND(SUM(total), 2) AS revenue,
       ROUND(AVG(fare), 2) AS avg_fare,
       ROUND(AVG(distance), 2) AS avg_miles,
       ROUND(AVG(duration_min), 1) AS avg_minutes
FROM trips;

-- name: revenue_by_borough
SELECT pickup_borough AS borough, COUNT(*) AS trips, ROUND(SUM(total), 2) AS revenue,
       ROUND(100.0 * SUM(total) / (SELECT SUM(total) FROM trips), 1) AS revenue_share_pct
FROM trips GROUP BY pickup_borough ORDER BY revenue DESC;

-- name: trips_by_hour
SELECT hour, COUNT(*) AS trips, ROUND(AVG(speed_mph), 1) AS avg_speed_mph
FROM trips GROUP BY hour ORDER BY hour;

-- name: weekday_vs_weekend
SELECT CASE WHEN is_weekend THEN 'Weekend' ELSE 'Weekday' END AS day_type,
       COUNT(*) AS trips,
       ROUND(COUNT(*) * 1.0 / COUNT(DISTINCT date(pickup)), 1) AS trips_per_day,
       ROUND(AVG(distance), 2) AS avg_miles
FROM trips GROUP BY day_type;

-- name: tips_by_payment
-- Cash tips are usually not recorded by the meter, which this query exposes.
SELECT payment, COUNT(*) AS trips, ROUND(AVG(tip_pct), 1) AS avg_tip_pct,
       ROUND(100.0 * SUM(tip > 0) / COUNT(*), 1) AS pct_trips_with_tip
FROM trips GROUP BY payment ORDER BY trips DESC;

-- name: top_pickup_zones_per_borough
-- Window function: rank zones inside each borough and keep the top 3.
SELECT borough, zone, trips, rank_in_borough FROM (
  SELECT pickup_borough AS borough, pickup_zone AS zone, COUNT(*) AS trips,
         RANK() OVER (PARTITION BY pickup_borough ORDER BY COUNT(*) DESC) AS rank_in_borough
  FROM trips WHERE pickup_borough <> 'Unknown'
  GROUP BY pickup_borough, pickup_zone)
WHERE rank_in_borough <= 3 ORDER BY borough, rank_in_borough;

-- name: daily_trend
-- 7-day moving average of daily trips (window frame).
SELECT day, trips,
       ROUND(AVG(trips) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 1) AS trips_7day_avg
FROM (SELECT date(pickup) AS day, COUNT(*) AS trips FROM trips
      WHERE pickup >= '2019-03-01' GROUP BY day)
ORDER BY day;

-- name: yellow_vs_green
SELECT color, COUNT(*) AS trips, ROUND(AVG(distance), 2) AS avg_miles, ROUND(AVG(fare), 2) AS avg_fare,
       ROUND(100.0 * SUM(pickup_borough = 'Manhattan') / COUNT(*), 1) AS pct_from_manhattan
FROM trips GROUP BY color;

-- name: airport_trips
SELECT CASE WHEN pickup_zone LIKE '%Airport%' OR dropoff_zone LIKE '%Airport%' THEN 'Airport' ELSE 'Non-airport' END AS trip_type,
       COUNT(*) AS trips, ROUND(AVG(total), 2) AS avg_total, ROUND(SUM(total), 2) AS revenue
FROM trips GROUP BY trip_type;
