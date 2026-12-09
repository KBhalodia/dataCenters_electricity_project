# CS 210 — Do data centers raise residential electricity bills?
Sia Risbud · Avantika Banerjee · Kavya Bhalodia

## Folder
- `data_raw/` — the raw downloads (untouched)
  - `datacenters_raw.json` — ATLAS global data center list, 25,757 rows (github.com/Ringmast4r/Global-Data-Center-Map)
  - `eia_state_monthly.csv` — EIA retail price/sales/customers by state, month and sector, 2001–2026, 63,036 rows (EIA data via github.com/kilowatthq/us-electricity-prices-by-state)
  - `owid_energy.csv` — country-year electricity demand, generation, renewables (Ember + Energy Institute via github.com/owid/energy-data)
  - `wb_gdp.csv`, `wb_inflation.csv` — World Bank GDP and CPI inflation (via github.com/datasets/gdp and /inflation)
  - `eurostat_household_prices.csv` — Eurostat nrg_pc_204, household electricity prices for ~40 European countries, twice a year 2007–2026
  - `sql/schema.sql` — tables, keys, indexes · `sql/views.sql` — `v_state_year`, `v_country_year`
  - `notebooks/project_pipeline.ipynb` — main pipeline: clean → PostgreSQL → runs 02 → views → EDA → regressions with p-values → runs 03
  - `notebooks/02_cleaning_round2.ipynb` — deduplication + recovering locations → table data_centers_clean
  - `notebooks/03_regression_random_forest.ipynb` — baselines, linear regression, Random Forest (time-based split) → results CSVs in data_clean/
  - `figures/` — charts the notebook saves · `results.json` — every number quoted in the report

## Run it
1. Install PostgreSQL and create a database: `createdb electricity_dc`
2. `pip install -r requirements.txt`
3. Open `notebooks/project_pipeline.ipynb` in Jupyter, set `DB_URL` in the first code cell to your login, and Run All (about 1–2 minutes).

## Credits
Data centers (c) Ringmast4r - Global-Data-Center-Map, https://github.com/Ringmast4r/Global-Data-Center-Map
Source: U.S. Energy Information Administration, via KilowattHQ. Our World in Data energy dataset (Ember, Energy Institute). World Bank Open Data.
