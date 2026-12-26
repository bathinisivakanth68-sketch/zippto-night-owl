-- Zippto Night Owl: SQL versions of the 12 business questions (DuckDB syntax).
-- Run: duckdb < queries.sql   (from the repo root; Q10 and Q11 also need the raw orders.csv)
-- Night = hour 0-3 IST. Since launch = post = 1 (orders on or after 28 Sep 2026).
-- Margin = 22% x (gmv - discount) + delivery_fee - rider_cost - packaging - night store cost.

CREATE OR REPLACE VIEW orders AS SELECT * FROM read_csv_auto('data_clean/orders_clean.csv.gz');
CREATE OR REPLACE VIEW customers AS SELECT * FROM read_csv_auto('data_clean/customers.csv.gz');
CREATE OR REPLACE VIEW stores AS SELECT * FROM read_csv_auto('data_clean/stores.csv');

-- Delivered orders since launch, with margin before store cost
CREATE OR REPLACE VIEW p AS
SELECT *, 0.22 * (gmv - discount) + delivery_fee - rider_cost - packaging AS cm_before_store
FROM orders WHERE delivered = 1 AND post = 1;

-- Night store cost: every night-enabled store, every night since launch, with or without orders
CREATE OR REPLACE VIEW store_cost AS
SELECT s.city, COUNT(*) * (SELECT COUNT(DISTINCT CAST(date AS DATE)) FROM p) * 2300.0 AS night_store_cost
FROM stores s WHERE s.night_enabled GROUP BY s.city;

-- Q1 Delivered orders after cleaning, all 16 weeks
SELECT COUNT(*) AS q1_delivered_orders FROM orders WHERE delivered = 1;

-- Q2 Net GMV by city since launch, ranked
SELECT city, ROUND(SUM(net_gmv), 0) AS net_gmv FROM p GROUP BY city ORDER BY net_gmv DESC;

-- Q3 Night share of orders since launch (%)
SELECT ROUND(100.0 * AVG(night), 2) AS q3_night_share_pct FROM p;

-- Q4 Average order value (GMV), night and day
SELECT CASE WHEN night = 1 THEN 'night' ELSE 'day' END AS period, ROUND(AVG(gmv), 2) AS q4_aov
FROM p GROUP BY night ORDER BY night DESC;

-- Q5 On-time %, night and day
SELECT CASE WHEN night = 1 THEN 'night' ELSE 'day' END AS period, ROUND(100.0 * AVG(on_time), 2) AS q5_on_time_pct
FROM p GROUP BY night ORDER BY night DESC;

-- Q6 Contribution margin per order, night and day
SELECT 'night' AS period,
       ROUND((SUM(cm_before_store) - (SELECT SUM(night_store_cost) FROM store_cost)) / COUNT(*), 2) AS q6_margin_per_order
FROM p WHERE night = 1
UNION ALL
SELECT 'day', ROUND(AVG(cm_before_store), 2) FROM p WHERE night = 0;

-- Q7 City with the most negative margin per night order
SELECT p.city, ROUND((SUM(cm_before_store) - ANY_VALUE(sc.night_store_cost)) / COUNT(*), 2) AS q7_night_margin_per_order
FROM p JOIN store_cost sc ON sc.city = p.city
WHERE night = 1 GROUP BY p.city ORDER BY q7_night_margin_per_order;

-- Q8 Night repeat rate: customers with 2+ night orders, among customers with any night order
SELECT ROUND(100.0 * AVG(CASE WHEN n >= 2 THEN 1 ELSE 0 END), 2) AS q8_night_repeat_pct
FROM (SELECT customer_id, COUNT(*) AS n FROM p WHERE night = 1 GROUP BY customer_id);

-- Q9 Refund rate (refunded GMV as % of GMV), night and day
SELECT CASE WHEN night = 1 THEN 'night' ELSE 'day' END AS period,
       ROUND(100.0 * SUM(refund) / SUM(gmv), 2) AS q9_refund_rate_pct
FROM p GROUP BY night ORDER BY night DESC;

-- Q10 Duplicate order rows removed (raw file: rows minus distinct order_id)
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS q10_duplicate_rows FROM read_csv_auto('orders.csv');

-- Q11 Raw rows stamped in UTC (timestamp text ends in Z; read as text so the Z is kept)
SELECT COUNT(*) AS q11_utc_rows FROM read_csv('orders.csv', all_varchar = true) WHERE created_at LIKE '%Z';

-- Q12 Night orders per assigned user, free delivery vs control, and % lift
WITH per_user AS (
  SELECT c.customer_id, c.experiment_group, COUNT(p.order_id) AS night_orders
  FROM customers c LEFT JOIN p ON p.customer_id = c.customer_id AND p.night = 1
  GROUP BY c.customer_id, c.experiment_group),
g AS (SELECT experiment_group, AVG(night_orders) AS per_user FROM per_user GROUP BY experiment_group)
SELECT ROUND(MAX(per_user) FILTER (WHERE experiment_group = 'free_delivery'), 4) AS free_delivery,
       ROUND(MAX(per_user) FILTER (WHERE experiment_group = 'control'), 4) AS control,
       ROUND(100 * (MAX(per_user) FILTER (WHERE experiment_group = 'free_delivery') /
                    MAX(per_user) FILTER (WHERE experiment_group = 'control') - 1), 2) AS q12_lift_pct
FROM g;
