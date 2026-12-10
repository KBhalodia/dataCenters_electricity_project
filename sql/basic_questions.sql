-- =============================================================================
-- CS 210 project: basic questions answered with SQL
-- =============================================================================
-- Run this AFTER the notebook has built the database (schema.sql, the tables,
-- data_centers_clean, and views.sql). Every query here is read-only (SELECT),
-- so it cannot change or break anything.
--
-- Two words that are easy to mix up:
--   PRICE = cents per kWh (how expensive each unit of electricity is)
--   BILL  = dollars a household pays per month (price x how much they use)
-- A state can have a low price but a high bill if people use a lot of power
-- (e.g. hot southern states running air conditioning).
--
-- Monthly bill formula used below:
--   revenue_million_usd * 1,000,000 / customers  =  dollars per customer
-- EIA has customer counts only from 2008 onward, so bill queries start in 2008.
-- 2026 is only a partial year, so "latest year" questions use 2025.
-- =============================================================================


-- Q1. Which states had the HIGHEST average monthly residential bill in 2025?
SELECT s.state_name,
       ROUND(SUM(m.revenue_million_usd) * 1000000
             / AVG(m.customers) / 12, 2)            AS avg_monthly_bill_usd
FROM state_electricity_monthly m
JOIN states s USING (state_code)
WHERE m.sector = 'RES'
  AND EXTRACT(YEAR FROM m.period) = 2025
GROUP BY s.state_name
ORDER BY avg_monthly_bill_usd DESC
LIMIT 10;


-- Q2. ...and which had the LOWEST average monthly bill in 2025?
SELECT s.state_name,
       ROUND(SUM(m.revenue_million_usd) * 1000000
             / AVG(m.customers) / 12, 2)            AS avg_monthly_bill_usd
FROM state_electricity_monthly m
JOIN states s USING (state_code)
WHERE m.sector = 'RES'
  AND EXTRACT(YEAR FROM m.period) = 2025
GROUP BY s.state_name
ORDER BY avg_monthly_bill_usd ASC
LIMIT 10;


-- Q3. Highest single monthly bill ever recorded: which state and which month?
SELECT s.state_name,
       TO_CHAR(m.period, 'Mon YYYY')                AS month,
       ROUND(m.revenue_million_usd * 1000000 / m.customers, 2) AS bill_usd
FROM state_electricity_monthly m
JOIN states s USING (state_code)
WHERE m.sector = 'RES'
  AND m.customers > 0
ORDER BY bill_usd DESC
LIMIT 5;


-- Q4. Which states had the most EXPENSIVE electricity per kWh in 2025?
--     (uses the v_state_year view, which already does the yearly math)
SELECT state_name,
       ROUND(res_price_cents, 2) AS res_price_cents_per_kwh
FROM v_state_year
WHERE year = 2025
ORDER BY res_price_cents DESC
LIMIT 10;


-- Q5. Whose price went up the MOST from 2019 to 2025 (in percent)?
--     2019 = before the AI data center boom, 2025 = latest full year.
SELECT a.state_name,
       ROUND(a.res_price_cents, 2)                              AS price_2019,
       ROUND(b.res_price_cents, 2)                              AS price_2025,
       ROUND((b.res_price_cents / a.res_price_cents - 1) * 100, 1) AS change_pct
FROM v_state_year a
JOIN v_state_year b ON b.state_code = a.state_code AND b.year = 2025
WHERE a.year = 2019
ORDER BY change_pct DESC
LIMIT 10;


-- Q6. How has the average U.S. household bill changed year by year?
--     (whole country added together, 2008-2025)
SELECT EXTRACT(YEAR FROM period)::INT                          AS year,
       ROUND(100 * SUM(revenue_million_usd)
             / SUM(sales_million_kwh), 2)                       AS us_price_cents_per_kwh,
       ROUND(SUM(revenue_million_usd) * 1000000
             / (SUM(customers) / 12.0) / 12, 2)                 AS us_avg_monthly_bill_usd
FROM state_electricity_monthly
WHERE sector = 'RES'
  AND period BETWEEN '2008-01-01' AND '2025-12-01'
GROUP BY year
ORDER BY year;


-- Q7. Which month of the year has the highest bills, on average across all states?
--     (shows the summer air-conditioning and winter heating peaks)
SELECT EXTRACT(MONTH FROM period)::INT                          AS month_num,
       TO_CHAR(MIN(period), 'Month')                            AS month_name,
       ROUND(SUM(revenue_million_usd) * 1000000 / SUM(customers), 2) AS avg_bill_usd
FROM state_electricity_monthly
WHERE sector = 'RES'
  AND period BETWEEN '2008-01-01' AND '2025-12-01'
GROUP BY month_num
ORDER BY avg_bill_usd DESC;


-- Q8. Which states have the most data centers?
--     dc_existing counts 'Operating' + 'Unknown' status (same rule as the notebook).
SELECT state_name, dc_existing, dc_planned
FROM v_state_year
WHERE year = 2025
ORDER BY dc_existing DESC
LIMIT 10;


-- Q9. Which states have the most data centers per 100,000 households?
--     (fairer than raw counts, because big states naturally have more of everything)
SELECT state_name,
       dc_existing,
       ROUND(res_customers)                                     AS households,
       ROUND(dc_existing / res_customers * 100000, 1)           AS dc_per_100k_households
FROM v_state_year
WHERE year = 2025
ORDER BY dc_per_100k_households DESC
LIMIT 10;


-- Q10. Did the top 10 data center states see bigger price increases (2019-2025)?
--      This is the project's main question in one query. "Top 10" = most
--      data centers per household. Simple average: every state counts equally.
WITH change AS (
    SELECT b.state_code,
           b.dc_existing / b.res_customers * 100000             AS dc_density,
           (b.res_price_cents / a.res_price_cents - 1) * 100    AS change_pct
    FROM v_state_year a
    JOIN v_state_year b ON b.state_code = a.state_code AND b.year = 2025
    WHERE a.year = 2019
),
ranked AS (
    SELECT *, RANK() OVER (ORDER BY dc_density DESC) AS density_rank
    FROM change
)
SELECT CASE WHEN density_rank <= 10 THEN 'Top 10 data center states'
            ELSE 'Other 41 states' END                          AS grp,
       COUNT(*)                                                 AS states,
       ROUND(AVG(change_pct), 1)                                AS avg_price_change_pct
FROM ranked
GROUP BY grp;


-- Q11. Which companies operate the most data centers in the U.S.?
SELECT company,
       COUNT(*)                     AS data_centers,
       COUNT(DISTINCT state_code)   AS states_present_in
FROM data_centers_clean
WHERE country_iso3 = 'USA'
  AND company IS NOT NULL
GROUP BY company
ORDER BY data_centers DESC
LIMIT 10;


-- Q12. Which countries have the most data centers? (canceled ones excluded)
SELECT c.name        AS country,
       COUNT(*)      AS data_centers
FROM data_centers_clean d
JOIN countries c ON c.iso3 = d.country_iso3
WHERE d.status <> 'Canceled'
GROUP BY c.name
ORDER BY data_centers DESC
LIMIT 10;
