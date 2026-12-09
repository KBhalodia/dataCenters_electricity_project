-- CS 210 project: Do data centers raise residential electricity bills?
-- PostgreSQL schema (run once; the notebook runs it for you)

DROP VIEW  IF EXISTS v_state_year CASCADE;
DROP VIEW  IF EXISTS v_country_year CASCADE;
DROP TABLE IF EXISTS data_centers, state_electricity_monthly, country_energy_yearly,
                     economic_indicators, country_household_prices, states, countries CASCADE;

-- Lookup tables -------------------------------------------------------------
CREATE TABLE countries (
    iso3        CHAR(3) PRIMARY KEY,
    name        TEXT NOT NULL
);

CREATE TABLE states (
    state_code  CHAR(2) PRIMARY KEY,
    state_name  TEXT NOT NULL
);

-- Facts ---------------------------------------------------------------------
CREATE TABLE data_centers (
    dc_id         SERIAL PRIMARY KEY,
    name          TEXT,
    company       TEXT,
    city          TEXT,
    state_code    CHAR(2) REFERENCES states(state_code),     -- US only
    country_iso3  CHAR(3) REFERENCES countries(iso3),
    status        TEXT CHECK (status IN ('Operating','Planned','Canceled','Unknown')),
    capacity_mw   NUMERIC,
    latitude      NUMERIC,
    longitude     NUMERIC
);

CREATE TABLE state_electricity_monthly (
    state_code          CHAR(2) REFERENCES states(state_code),
    period              DATE,            -- first day of the month
    sector              TEXT CHECK (sector IN ('ALL','RES','COM','IND')),
    price_cents_per_kwh NUMERIC,
    revenue_million_usd NUMERIC,
    sales_million_kwh   NUMERIC,
    customers           BIGINT,
    PRIMARY KEY (state_code, period, sector)
);

CREATE TABLE country_energy_yearly (
    iso3                      CHAR(3) REFERENCES countries(iso3),
    year                      INT,
    population                NUMERIC,
    electricity_demand_twh    NUMERIC,
    demand_per_capita_kwh     NUMERIC,
    renewables_share_elec     NUMERIC,
    PRIMARY KEY (iso3, year)
);

CREATE TABLE economic_indicators (
    iso3          CHAR(3) REFERENCES countries(iso3),
    year          INT,
    gdp_usd       NUMERIC,
    inflation_pct NUMERIC,
    PRIMARY KEY (iso3, year)
);

-- Eurostat household electricity prices (band DC: 2,500-4,999 kWh/yr, all taxes), annual average of 2 semesters
CREATE TABLE country_household_prices (
    iso3            CHAR(3) REFERENCES countries(iso3),
    year            INT,
    price_eur_kwh   NUMERIC,     -- for comparing levels across countries
    price_nat_kwh   NUMERIC,     -- national currency: for percent change (no exchange-rate noise)
    semesters       INT,         -- 2 = full year
    flagged         BOOLEAN,     -- any estimated/provisional/definition-differs flag
    PRIMARY KEY (iso3, year)
);

-- Indexes on the columns we filter and join on most ------------------------
CREATE INDEX idx_dc_state   ON data_centers(state_code);
CREATE INDEX idx_dc_country ON data_centers(country_iso3);
CREATE INDEX idx_sem_period ON state_electricity_monthly(period);
CREATE INDEX idx_sem_sector ON state_electricity_monthly(sector, state_code);
