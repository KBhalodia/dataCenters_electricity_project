# Data Dictionary

Every table and view in the `electricity_dc` PostgreSQL database, what each column means, and where it comes from.

**Key:** PK = primary key (unique ID for each row) · FK = foreign key (points to a row in another table)

---

## Lookup tables

### `countries` — 232 rows
One row per country used anywhere in the project.

| Column | Type | Meaning |
|---|---|---|
| `iso3` | CHAR(3), **PK** | 3-letter country code, e.g. `USA`, `GBR`, `DEU` |
| `name` | TEXT | Country name from the `pycountry` library. If `pycountry` doesn't know the code, the code itself is stored (e.g. Kosovo is stored with name `XKX`) |

### `states` — 51 rows
The 50 U.S. states plus Washington DC.

| Column | Type | Meaning |
|---|---|---|
| `state_code` | CHAR(2), **PK** | 2-letter postal code, e.g. `VA`, `TX` |
| `state_name` | TEXT | Full name, e.g. `Virginia` |

---

## Data center tables

### `data_centers` — 25,634 rows (cleaning round 1)
The global data center list after the main notebook's cleaning: country spellings fixed, U.S. states filled in, exact duplicates removed. Built in `project_pipeline.ipynb`.

| Column | Type | Meaning |
|---|---|---|
| `dc_id` | SERIAL, **PK** | Auto-numbered row ID |
| `name` | TEXT | Facility name, e.g. `EdgeConneX CHI01` |
| `company` | TEXT | Operator, as spelled in the source |
| `city` | TEXT | City (often missing) |
| `state_code` | CHAR(2), **FK → states** | U.S. state. Always empty for non-U.S. facilities |
| `country_iso3` | CHAR(3), **FK → countries** | Country code |
| `status` | TEXT | `Operating`, `Planned`, `Canceled` or `Unknown`. Blank status was set to `Unknown` (treated as an existing listing) |
| `capacity_mw` | NUMERIC | Power capacity in megawatts. Known for only 847 rows; zero or negative values were set to empty |
| `latitude`, `longitude` | NUMERIC | Map coordinates: the exact point if listed, otherwise the city center. About half (53%) are still missing |

### `data_centers_clean` — 19,281 rows (cleaning round 2)
The final, trustworthy list. **This is the table the views and the analysis actually use.** Built in `02_cleaning_round2.ipynb` by merging near-duplicates and recovering locations from facility names. Also saved as `data_clean/data_centers_clean.csv`.

It has the same columns as `data_centers` (except `dc_id`), plus two new ones:

| Column | Type | Meaning |
|---|---|---|
| `copies` | INT | How many rows from `data_centers` were merged into this one facility (1 = no duplicates found) |
| `location_source` | TEXT | `name` if the country was taken from the facility's name (e.g. "Krakow Data Center" → Poland); empty otherwise. **Exception:** 378 rows that were flagged for review and then accepted also got their country from the name, but are left empty here |

> Note: this table is written by pandas (`to_sql`), so it has **no primary key or foreign keys** in the database, even though `state_code` and `country_iso3` contain the same codes as the lookup tables.

---

## Electricity and economic tables

### `state_electricity_monthly` — 63,036 rows
U.S. government (EIA) electricity data: one row per state × month × sector, January 2001 – September 2026.

| Column | Type | Meaning |
|---|---|---|
| `state_code` | CHAR(2), **PK, FK → states** | State |
| `period` | DATE, **PK** | The month, stored as its first day (`2025-07-01` = July 2025) |
| `sector` | TEXT, **PK** | Who bought the power: `RES` = homes, `COM` = businesses (**includes data centers**), `IND` = factories, `ALL` = total |
| `price_cents_per_kwh` | NUMERIC | Average price that month, in cents per kilowatt-hour |
| `revenue_million_usd` | NUMERIC | Total money customers paid that month, in millions of dollars |
| `sales_million_kwh` | NUMERIC | Total electricity sold that month, in millions of kWh |
| `customers` | BIGINT | Number of customer accounts. **Missing before 2008** |

Useful formula: monthly bill per household = `revenue_million_usd * 1,000,000 / customers` (sector `RES`).

### `country_energy_yearly` — 5,549 rows
Our World in Data (Ember / Energy Institute): one row per country per year, 2000 onward. Regional totals like "World" or "Europe" were removed.

| Column | Type | Meaning |
|---|---|---|
| `iso3` | CHAR(3), **PK, FK → countries** | Country |
| `year` | INT, **PK** | Year |
| `population` | NUMERIC | Number of people |
| `electricity_demand_twh` | NUMERIC | Total electricity used, in terawatt-hours (1 TWh = 1 billion kWh) |
| `demand_per_capita_kwh` | NUMERIC | Electricity used per person, in kWh |
| `renewables_share_elec` | NUMERIC | Percent of electricity from renewable sources |

### `economic_indicators` — 5,427 rows
World Bank: one row per country per year, 2000 onward. Used as control variables.

| Column | Type | Meaning |
|---|---|---|
| `iso3` | CHAR(3), **PK, FK → countries** | Country |
| `year` | INT, **PK** | Year |
| `gdp_usd` | NUMERIC | Size of the economy, in U.S. dollars |
| `inflation_pct` | NUMERIC | Consumer price inflation that year, in percent |

### `country_household_prices` — 740 rows
Eurostat household electricity prices for 41 European countries. Uses one typical household size (2,500–4,999 kWh per year), with all taxes included. Eurostat reports twice a year, so the two halves are averaged.

| Column | Type | Meaning |
|---|---|---|
| `iso3` | CHAR(3), **PK, FK → countries** | Country |
| `year` | INT, **PK** | Year |
| `price_eur_kwh` | NUMERIC | Price in euros per kWh. Use this to **compare countries** |
| `price_nat_kwh` | NUMERIC | Price in the country's own currency. Use this for **percent change over time**, because exchange-rate swings don't distort it |
| `semesters` | INT | How many half-year reports went into the average (2 = full year, 1 = partial) |
| `flagged` | BOOLEAN | `true` if Eurostat marked any value as estimated, provisional or defined differently |

---

## Views (saved queries in `views.sql`)

### `v_state_year` — 1,275 rows (51 states × 2001–2025)
One row per state per **complete** year. This is what the charts, regressions and dashboard read.

| Column | Meaning |
|---|---|
| `state_code`, `state_name`, `year` | Which state and year |
| `res_price_cents` | Yearly home electricity price in cents per kWh, calculated as total revenue ÷ total kWh × 100 (a weighted average, so high-use months count more) |
| `res_sales_mkwh` | Electricity sold to homes that year (million kWh) |
| `com_sales_mkwh` | Electricity sold to businesses that year (million kWh). Rising fast = a possible data center signal |
| `ind_sales_mkwh` | Electricity sold to factories that year (million kWh) |
| `res_customers` | Average number of household accounts that year |
| `months` | Months of data. Always 12, because incomplete years are filtered out |
| `dc_existing` | Data centers in the state with status `Operating` or `Unknown` |
| `dc_planned` | Data centers with status `Planned` |
| `planned_mw` | Total megawatts of planned data centers (0 if unknown) |

> Important: the data center counts are a **snapshot of today's list**, so they are the same number in every year for a state. They do not show how many data centers existed in, say, 2010.

### `v_country_year` — 5,549 rows
One row per country per year: energy, economy, data centers and European prices combined.

| Column | Meaning |
|---|---|
| `iso3`, `name`, `year` | Which country and year |
| `population`, `electricity_demand_twh`, `demand_per_capita_kwh`, `renewables_share_elec` | From `country_energy_yearly` |
| `gdp_usd`, `inflation_pct` | From `economic_indicators` |
| `gdp_per_capita` | `gdp_usd ÷ population` |
| `dc_count` | Data centers in the country, excluding `Canceled` (same snapshot caveat as above) |
| `price_eur_kwh`, `price_nat_kwh`, `price_semesters` | From `country_household_prices`. Empty for countries outside Europe |

---

## Output CSVs in `data_clean/` (not database tables)

| File | What it holds |
|---|---|
| `data_centers_clean.csv` | Copy of the `data_centers_clean` table |
| `state_counts_before_after.csv` | Data centers per state before vs. after cleaning round 2, with % change |
| `model_results.csv` | MAE, RMSE and R² for the baselines, linear regression and random forest |
| `regression_comparison.csv` | Simple vs. multiple linear regression (RMSE, R²) |
| `regression_coefficients.csv` | How much each input moves the multiple regression's prediction |
| `rf_comparison.csv` | Random forest with vs. without commercial-sales growth |
| `feature_importance.csv` | Which inputs the random forest relied on most |
| `rf_error_by_year.csv` | Random forest vs. baseline error for each test year, 2020–2025 (from the error-by-year cell in notebook 03) |
