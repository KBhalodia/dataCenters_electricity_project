## Database diagram

### How the tables connect
Lines show foreign keys: each row on the "many" side points to one row on the "one" side. Full column descriptions are in [`DATA_DICTIONARY.md`](DATA_DICTIONARY.md).

```mermaid
erDiagram
    states ||--o{ state_electricity_monthly : "has monthly prices"
    states ||--o{ data_centers : "located in"
    countries ||--o{ data_centers : "located in"
    countries ||--o{ country_energy_yearly : "has yearly energy"
    countries ||--o{ economic_indicators : "has GDP and inflation"
    countries ||--o{ country_household_prices : "has EU prices"
    data_centers ||..|| data_centers_clean : "deduplicated into"

    states {
        char state_code PK
        text state_name
    }
    countries {
        char iso3 PK
        text name
    }
    data_centers {
        int dc_id PK
        text name
        text company
        char state_code FK
        char country_iso3 FK
        text status
        numeric capacity_mw
    }
    data_centers_clean {
        text name
        text company
        char state_code
        char country_iso3
        text status
        int copies
        text location_source
    }
    state_electricity_monthly {
        char state_code PK
        date period PK
        text sector PK
        numeric price_cents_per_kwh
        numeric revenue_million_usd
        numeric sales_million_kwh
        bigint customers
    }
    country_energy_yearly {
        char iso3 PK
        int year PK
        numeric electricity_demand_twh
        numeric demand_per_capita_kwh
    }
    economic_indicators {
        char iso3 PK
        int year PK
        numeric gdp_usd
        numeric inflation_pct
    }
    country_household_prices {
        char iso3 PK
        int year PK
        numeric price_eur_kwh
        numeric price_nat_kwh
    }
```

### How data flows from raw files to the dashboard

```mermaid
flowchart LR
    subgraph RAW["data_raw/"]
        J[datacenters_raw.json]
        E[eia_state_monthly.csv]
        O[owid_energy.csv]
        W[wb_gdp.csv + wb_inflation.csv]
        U[eurostat_household_prices.csv]
    end

    subgraph DB["PostgreSQL tables"]
        DC[data_centers]
        DCC[data_centers_clean]
        SEM[state_electricity_monthly]
        CEY[country_energy_yearly]
        EI[economic_indicators]
        CHP[country_household_prices]
        ST[states]
        CO[countries]
    end

    subgraph VIEWS["Views"]
        VS[v_state_year]
        VC[v_country_year]
    end

    J --> DC -- "notebook 02" --> DCC
    E --> SEM
    O --> CEY
    W --> EI
    U --> CHP

    SEM --> VS
    ST --> VS
    DCC --> VS
    CEY --> VC
    EI --> VC
    CHP --> VC
    CO --> VC
    DCC --> VC

    VS --> OUT[Charts, models, dashboard, basic_questions.sql]
    VC --> OUT
```

### Plain-text version (for viewers that can't draw diagrams)

```
                 ┌──────────┐                         ┌─────────────┐
                 │  states  │                         │  countries  │
                 │──────────│                         │─────────────│
                 │PK code   │                         │PK iso3      │
                 └────┬─────┘                         └──────┬──────┘
          ┌───────────┴─────────┐        ┌──────────┬────────┼──────────────┐
          ▼                     ▼        ▼          ▼        ▼              ▼
┌───────────────────────┐ ┌──────────────────┐ ┌────────────────┐ ┌─────────────┐ ┌──────────────────────┐
│state_electricity_     │ │  data_centers    │ │country_energy_ │ │ economic_   │ │country_household_    │
│monthly                │ │  (round 1)       │ │yearly          │ │ indicators  │ │prices (Europe)       │
│PK state+month+sector  │ │PK dc_id          │ │PK iso3+year    │ │PK iso3+year │ │PK iso3+year          │
└──────────┬────────────┘ └───────┬──────────┘ └───────┬────────┘ └──────┬──────┘ └──────────┬───────────┘
           │                      │ notebook 02        │                 │                   │
           │                      ▼                    │                 │                   │
           │             ┌──────────────────┐          │                 │                   │
           │             │data_centers_clean│          │                 │                   │
           │             └───┬──────────┬───┘          │                 │                   │
           ▼                 ▼          ▼              ▼                 ▼                   ▼
        ┌──────────────────────┐    ┌────────────────────────────────────────────────────────────┐
        │  VIEW v_state_year   │    │                    VIEW v_country_year                     │
        └──────────┬───────────┘    └─────────────────────────────┬──────────────────────────────┘
                   └───────────────► charts · models · dashboard ◄┘
```
