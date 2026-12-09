-- Views that the analysis notebook and the Streamlit dashboard both read from.

-- One row per US state per year 
CREATE OR REPLACE VIEW v_state_year AS
WITH monthly AS (
    SELECT state_code,
           EXTRACT(YEAR FROM period)::INT AS year,
           sector, revenue_million_usd, sales_million_kwh, customers
    FROM state_electricity_monthly
),
yearly AS (
    SELECT state_code, year,
           -- sales-weighted annual price: total revenue / total kWh, in cents
           100 * SUM(revenue_million_usd) FILTER (WHERE sector = 'RES')
               / NULLIF(SUM(sales_million_kwh) FILTER (WHERE sector = 'RES'), 0) AS res_price_cents,
           SUM(sales_million_kwh) FILTER (WHERE sector = 'RES') AS res_sales_mkwh,
           SUM(sales_million_kwh) FILTER (WHERE sector = 'COM') AS com_sales_mkwh,
           SUM(sales_million_kwh) FILTER (WHERE sector = 'IND') AS ind_sales_mkwh,
           AVG(customers)         FILTER (WHERE sector = 'RES') AS res_customers,
           COUNT(*)               FILTER (WHERE sector = 'RES') AS months
    FROM monthly
    GROUP BY state_code, year
),
dc AS (
    SELECT state_code,
           COUNT(*) FILTER (WHERE status IN ('Operating','Unknown'))  AS dc_existing,
           COUNT(*) FILTER (WHERE status = 'Planned')                 AS dc_planned,
           COALESCE(SUM(capacity_mw) FILTER (WHERE status = 'Planned'), 0) AS planned_mw
    FROM data_centers_clean
    WHERE state_code IS NOT NULL
    GROUP BY state_code
)
SELECT y.*, s.state_name,
       COALESCE(dc.dc_existing, 0) AS dc_existing,
       COALESCE(dc.dc_planned, 0)  AS dc_planned,
       COALESCE(dc.planned_mw, 0)  AS planned_mw
FROM yearly y
JOIN states s USING (state_code)
LEFT JOIN dc USING (state_code)
WHERE y.months = 12;

-- One row per country per year
CREATE OR REPLACE VIEW v_country_year AS
WITH dc AS (
    SELECT country_iso3 AS iso3, COUNT(*) AS dc_count
    FROM data_centers_clean
    WHERE country_iso3 IS NOT NULL AND status <> 'Canceled'
    GROUP BY country_iso3
)
SELECT c.iso3, c.name, e.year, e.population, e.electricity_demand_twh,
       e.demand_per_capita_kwh, e.renewables_share_elec,
       w.gdp_usd, w.gdp_usd / NULLIF(e.population, 0) AS gdp_per_capita,
       w.inflation_pct,
       COALESCE(dc.dc_count, 0) AS dc_count,
       p.price_eur_kwh, p.price_nat_kwh, p.semesters AS price_semesters
FROM country_energy_yearly e
JOIN countries c USING (iso3)
LEFT JOIN economic_indicators w USING (iso3, year)
LEFT JOIN dc USING (iso3)
LEFT JOIN country_household_prices p USING (iso3, year);
