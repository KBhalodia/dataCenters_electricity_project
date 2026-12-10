"""
CS 210 — Do data centers raise residential electricity bills?
Streamlit dashboard. Reads the PostgreSQL views built by notebooks/project_pipeline.ipynb.

Run from the project folder:   streamlit run dashboard/app.py
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import create_engine

# ---- CHANGE THIS if your PostgreSQL login is different ----
DB_URL = os.environ.get("DB_URL", "postgresql+psycopg2://localhost:5432/electricity_dc")

ROOT = Path(__file__).resolve().parent.parent          # the project folder
ACCENT, GREY = "#2563EB", "#9CA3AF"

st.set_page_config(page_title="Data Centers & Electricity Bills", page_icon="⚡", layout="wide")


# ---------------------------------------------------------------- data
@st.cache_resource
def get_engine():
    return create_engine(DB_URL)


@st.cache_data
def q(sql: str) -> pd.DataFrame:
    return pd.read_sql(sql, get_engine())


@st.cache_data
def load():
    sy = q("SELECT * FROM v_state_year ORDER BY state_code, year")
    cy = q("SELECT * FROM v_country_year")
    # data centers per 100k households, using each state's latest household count
    hh = sy.groupby("state_code").res_customers.max()
    st_dc = sy.drop_duplicates("state_code").set_index("state_code")[["state_name", "dc_existing", "dc_planned", "planned_mw"]]
    st_dc["per100k"] = st_dc.dc_existing / hh * 1e5
    p19 = sy[sy.year == 2019].set_index("state_code").res_price_cents
    p25 = sy[sy.year == 2025].set_index("state_code").res_price_cents
    st_dc["price_2019"], st_dc["price_2025"] = p19, p25
    st_dc["price_change_pct"] = (p25 / p19 - 1) * 100
    st_dc["density_rank"] = st_dc.per100k.rank(ascending=False).astype(int)
    return sy, cy, st_dc.reset_index()


def read_csv(name):
    path = ROOT / "data_clean" / name
    return pd.read_csv(path) if path.exists() else None


def read_results():
    path = ROOT / "results.json"
    return json.load(open(path)) if path.exists() else {}


try:
    sy, cy, states = load()
except Exception as e:
    st.error("Can't reach the database. Is Postgres.app running, and did you run `project_pipeline.ipynb`?")
    st.code(str(e)[:500])
    st.stop()
results = read_results()

# national (sales-weighted) average residential price per year
nat = (sy.assign(rev=sy.res_price_cents * sy.res_sales_mkwh).groupby("year")
         .agg(rev=("rev", "sum"), sales=("res_sales_mkwh", "sum")))
nat["price"] = nat.rev / nat.sales
us_change = (nat.loc[2025, "price"] / nat.loc[2019, "price"] - 1) * 100

# ---------------------------------------------------------------- layout
st.sidebar.title("⚡ Data Centers & Bills")
page = st.sidebar.radio("Go to", ["Overview", "State explorer", "U.S. map", "Data centers vs. prices",
                                  "Prediction models", "Europe", "Basic questions", "Data & pipeline"])
st.sidebar.markdown("---")
st.sidebar.caption("CS 210 · Sia Risbud, Avantika Banerjee, Kavya Bhalodia")
st.sidebar.caption("Data: EIA, ATLAS data center map, Eurostat, Our World in Data, World Bank")


def note(text):
    st.caption(text)


# ================================================================ 1. Overview
if page == "Overview":
    st.title("Do data centers raise household electricity bills?")
    st.markdown("AI is driving a boom in data center construction. We tested whether U.S. states with more data "
                "centers saw **household electricity prices rise faster** than other states, using 25 years of "
                "government price data.")

    c1, c2, c3, c4 = st.columns(4)
    n_fac = results.get("db_row_counts", {}).get("data_centers_clean") or int(q("SELECT COUNT(*) n FROM data_centers_clean").n[0])
    c1.metric("Data center facilities (cleaned)", f"{n_fac:,}")
    c2.metric("U.S. states + DC", f"{states.state_code.nunique()}")
    c3.metric("Years of price data", f"{sy.year.min()}–{sy.year.max()}")
    c4.metric("U.S. household price rise, 2019→2025", f"+{us_change:.0f}%")

    st.subheader("Data center states pay less, and their prices rose about as fast")
    top10 = states.nlargest(10, "per100k").state_code
    g = sy.assign(group=np.where(sy.state_code.isin(top10), "Top 10 states by data center density", "Other 41 states"))
    g = (g.assign(rev=g.res_price_cents * g.res_sales_mkwh).groupby(["year", "group"])
          .agg(rev=("rev", "sum"), sales=("res_sales_mkwh", "sum")).reset_index())
    g["price"] = g.rev / g.sales
    fig = px.line(g, x="year", y="price", color="group", markers=True,
                  color_discrete_map={"Top 10 states by data center density": ACCENT, "Other 41 states": GREY},
                  labels={"price": "Household price (¢/kWh)", "year": "", "group": ""})
    fig.update_layout(legend=dict(orientation="h", y=1.1), height=420)
    st.plotly_chart(fig, use_container_width=True)
    note(f"Top 10 by density: {', '.join(top10)}. Sales-weighted average price. Source: EIA.")

    st.subheader("What we found")
    m2 = results.get("ols_m2", {})
    a, b, c = st.columns(3)
    a.info("**Simple comparison: no penalty.** States with the most data centers have cheaper power, and their "
           "prices rose at about the same rate as everyone else's.")
    b.warning(f"**Small link once we control for other factors.** In a regression across states, more data "
              f"centers per household goes with slightly faster price growth"
              f"{' (p = ' + str(m2.get('p', {}).get('log_dc_per_100k')) + ')' if m2 else ''}. It's an association, not proof of cause.")
    c.success("**Weak predictor.** Adding the data center signal barely improves next-year price predictions. "
              "Fuel prices and inflation matter much more. Europe shows no link at all.")

# ================================================================ 2. State explorer
elif page == "State explorer":
    st.title("State explorer")
    names = states.sort_values("state_name")
    pick = st.selectbox("Pick a state", names.state_name, index=int(np.where(names.state_code == "VA")[0][0]))
    row = states[states.state_name == pick].iloc[0]
    d = sy[sy.state_code == row.state_code]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Data centers", f"{int(row.dc_existing):,}", f"{int(row.dc_planned)} planned", delta_color="off")
    c2.metric("Per 100k households", f"{row.per100k:.1f}", f"rank {row.density_rank} of 51", delta_color="off")
    c3.metric("Household price 2025", f"{row.price_2025:.1f}¢/kWh")
    c4.metric("Price change 2019→2025", f"{row.price_change_pct:+.0f}%",
              f"{row.price_change_pct - us_change:+.0f} pts vs U.S.", delta_color="inverse")

    left, right = st.columns(2)
    with left:
        fig = go.Figure()
        fig.add_scatter(x=nat.index, y=nat.price, name="U.S. average", line=dict(color=GREY, dash="dot"))
        fig.add_scatter(x=d.year, y=d.res_price_cents, name=pick, line=dict(color=ACCENT, width=3))
        fig.update_layout(title="Household electricity price (¢/kWh)", height=380, legend=dict(orientation="h", y=-0.15))
        st.plotly_chart(fig, use_container_width=True)
    with right:
        fig = px.bar(d, x="year", y=d.com_sales_mkwh / 1000, labels={"y": "TWh", "year": ""},
                     title="Commercial electricity use (TWh), our stand-in for data center load")
        fig.update_traces(marker_color=ACCENT)
        fig.update_layout(height=380)
        st.plotly_chart(fig, use_container_width=True)
    note("Data centers are billed as commercial customers, so rising commercial use is a sign of data center growth. "
         "Source: EIA monthly retail sales; data center counts from the cleaned ATLAS list.")

# ================================================================ 3. Map
elif page == "U.S. map":
    st.title("Where the data centers are, and where prices rose")
    choice = st.radio("Color the map by", ["Data centers per 100k households", "Number of data centers",
                                           "Household price change 2019→2025 (%)"], horizontal=True)
    col = {"Data centers per 100k households": "per100k", "Number of data centers": "dc_existing",
           "Household price change 2019→2025 (%)": "price_change_pct"}[choice]
    scale = "Blues" if col != "price_change_pct" else "Oranges"
    fig = px.choropleth(states, locations="state_code", locationmode="USA-states", scope="usa", color=col,
                        color_continuous_scale=scale, hover_name="state_name",
                        hover_data={"state_code": False, "dc_existing": True, "per100k": ":.1f", "price_change_pct": ":.1f"},
                        labels={"per100k": "per 100k households", "dc_existing": "data centers", "price_change_pct": "price change %"})
    fig.update_layout(height=560, margin=dict(l=0, r=0, t=10, b=0), coloraxis_colorbar=dict(title=""))
    st.plotly_chart(fig, use_container_width=True)
    t1, t2 = st.columns(2)
    t1.markdown("**Most data centers per household**")
    t1.dataframe(states.nlargest(10, "per100k")[["state_name", "dc_existing", "per100k", "price_change_pct"]]
                 .rename(columns={"state_name": "State", "dc_existing": "Data centers", "per100k": "Per 100k households",
                                  "price_change_pct": "Price change %"}).round(1), hide_index=True)
    t2.markdown("**Biggest price increases, 2019→2025**")
    t2.dataframe(states.nlargest(10, "price_change_pct")[["state_name", "dc_existing", "per100k", "price_change_pct"]]
                 .rename(columns={"state_name": "State", "dc_existing": "Data centers", "per100k": "Per 100k households",
                                  "price_change_pct": "Price change %"}).round(1), hide_index=True)

# ================================================================ 4. Scatter + regression
elif page == "Data centers vs. prices":
    st.title("Data center density vs. household price growth")
    s = states.dropna(subset=["price_change_pct"]).copy()
    s["log_density"] = np.log1p(s.per100k)
    fig = px.scatter(s, x="log_density", y="price_change_pct", text="state_code", trendline="ols",
                     labels={"log_density": "log(1 + data centers per 100k households)",
                             "price_change_pct": "Household price change 2019→2025 (%)"})
    fig.update_traces(marker=dict(size=9, color=ACCENT), textposition="top center", selector=dict(mode="markers+text"))
    fig.update_traces(line=dict(color=GREY), selector=dict(mode="lines"))
    fig.update_layout(height=520)
    st.plotly_chart(fig, use_container_width=True)
    r = s[["log_density", "price_change_pct"]].corr().iloc[0, 1]
    note(f"Correlation r = {r:.2f}: a weak positive link on its own. Each dot is a state (50 + DC).")

    if results.get("ols_m1"):
        st.subheader("Regression: does density still matter after controlling for other factors?")
        rows = []
        for key, label in [("ols_m1", "1: density only"), ("ols_m2", "2: + sales growth & 2019 price"),
                           ("ols_m2_noDC", "3: model 2 without Washington DC")]:
            m = results[key]
            rows.append({"Model": label, "States": m["n"], "Density coefficient": m["coef"]["log_dc_per_100k"],
                         "p-value": m["p"]["log_dc_per_100k"], "R²": m["R2"], "Adj. R²": m["adjR2"]})
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        st.markdown("**How to read it:** a p-value under 0.05 means the link is unlikely to be luck. Density isn't "
                    "significant on its own (model 1), but it becomes significant once we account for how much "
                    "electricity homes and businesses used (models 2–3). That's an **association**, not proof that "
                    "data centers caused the increase.")

# ================================================================ 5. Models
elif page == "Prediction models":
    st.title("Can we predict next year's price change?")
    st.markdown("Each row is one state in one year. Models learn from **2004–2019** and are tested on **2020–2025**, "
                "using only last year's information. We left out the data center counts on purpose: the list is a "
                "snapshot from today, so using it for past years would leak future information. Instead, "
                "**commercial electricity growth** stands in for data center load.")
    mr, imp, abl = read_csv("model_results.csv"), read_csv("feature_importance.csv"), read_csv("rf_comparison.csv")
    if mr is None:
        st.warning("Run project_pipeline.ipynb first: it creates data_clean/model_results.csv.")
        st.stop()
    left, right = st.columns(2)
    with left:
        fig = px.bar(mr.sort_values("MAE"), x="MAE", y="Model", orientation="h", text=mr.sort_values("MAE").MAE.round(2),
                     labels={"MAE": "Average error (percentage points)", "Model": ""},
                     title="Average prediction error (lower is better)")
        fig.update_traces(marker_color=[ACCENT if "Forest" in m else GREY for m in mr.sort_values("MAE").Model])
        fig.update_layout(height=360)
        st.plotly_chart(fig, use_container_width=True)
    with right:
        fig = px.bar(imp.sort_values("Importance"), x="Importance", y="Feature", orientation="h",
                     title="What the Random Forest relies on", labels={"Feature": ""})
        fig.update_traces(marker_color=[ACCENT if "com" in f else GREY for f in imp.sort_values("Importance").Feature])
        fig.update_layout(height=360)
        st.plotly_chart(fig, use_container_width=True)
    st.dataframe(mr.round(3), hide_index=True, use_container_width=True)
    if abl is not None:
        w, wo = abl.MAE.iloc[0], abl.MAE.iloc[1]
        st.info(f"**Does the data center signal help?** With commercial growth the Random Forest is off by "
                f"{w:.2f} points on average; without it, {wo:.2f}. A small improvement. Prices are hard to predict, "
                f"especially in 2022 when natural gas prices spiked.")

# ================================================================ 6. Europe
elif page == "Europe":
    st.title("International check: Europe (Eurostat household prices)")
    a, b = cy[(cy.year == 2019) & (cy.price_semesters == 2)].set_index("iso3"), cy[(cy.year == 2025) & (cy.price_semesters == 2)].set_index("iso3")
    e = pd.DataFrame({"name": b.name, "change": (b.price_nat_kwh / a.price_nat_kwh - 1) * 100,
                      "change_eur": (b.price_eur_kwh / a.price_eur_kwh - 1) * 100,
                      "per_million": b.dc_count / b.population * 1e6}).dropna(subset=["change", "per_million"])
    if "HRV" in e.index:                     # Croatia switched to the euro in 2023
        e.loc["HRV", "change"] = e.loc["HRV", "change_eur"]
    e = e.drop(index="TUR", errors="ignore")  # very high inflation: change is meaningless
    e = e[e.per_million > 0].reset_index()
    fig = px.scatter(e, x="per_million", y="change", text="iso3", log_x=True, trendline="ols",
                     trendline_options=dict(log_x=True), hover_name="name",
                     labels={"per_million": "Data centers per million people (log scale)",
                             "change": "Household price change 2019→2025 (%)"})
    fig.update_traces(marker=dict(size=9, color=ACCENT), textposition="top center", selector=dict(mode="markers+text"))
    fig.update_traces(line=dict(color=GREY), selector=dict(mode="lines"))
    fig.update_layout(height=520)
    st.plotly_chart(fig, use_container_width=True)
    r = np.corrcoef(np.log(e.per_million), e.change)[0, 1]
    note(f"{len(e)} European countries, r = {r:.2f}. Price change in each country's own currency "
         "(Croatia in euros because it adopted the euro in 2023; Türkiye left out because of very high inflation).")
    st.markdown("**Takeaway:** in Europe, countries with more data centers didn't see bigger household price "
                "increases. The biggest jumps came with the 2022 gas crisis and national energy policy.")

# ================================================================ Basic questions
elif page == "Basic questions":
    st.title("Basic questions about bills, prices and data centers")
    st.markdown("Each answer comes from a query in `sql/basic_questions.sql`, run live on the database.")

    # split the .sql file into separate queries, and use each "-- Q" comment as the question title
    sql_text = (ROOT / "sql" / "basic_questions.sql").read_text()
    questions = {}
    for block in sql_text.split(";"):
        if "SELECT" not in block:
            continue
        lines = block.strip().splitlines()
        title = next(line for line in lines if line.startswith("-- Q"))
        questions[title[3:]] = block

    pick = st.selectbox("Pick a question", list(questions))
    answer = q(questions[pick])

    left, right = st.columns([2, 3])
    with left:
        st.dataframe(answer, hide_index=True, use_container_width=True)
    with right:
        label = answer.select_dtypes(exclude="number").columns[0] if "year" not in answer else "year"
        numbers = [c for c in answer.select_dtypes(include="number").columns if c not in ("year", "month_num")]
        # start with the column the query sorts by (its ORDER BY), otherwise the last one
        sort_col = questions[pick].split("ORDER BY")[-1].split()[0] if "ORDER BY" in questions[pick] else ""
        default = numbers.index(sort_col) if sort_col in numbers else len(numbers) - 1
        value = st.selectbox("Chart this column", numbers, index=default)
        if label == "year":
            fig = px.line(answer, x="year", y=value, markers=True, color_discrete_sequence=[ACCENT])
        else:
            fig = px.bar(answer, x=label, y=value, color_discrete_sequence=[ACCENT])
        fig.update_layout(height=420, xaxis_title="", yaxis_title=value)
        st.plotly_chart(fig, use_container_width=True)

    with st.expander("Show the SQL"):
        st.code(questions[pick].strip(), language="sql")
    note("Bills = revenue ÷ customers, so they start in 2008 (EIA has no customer counts before that). "
         "2025 is the latest full year. Source: EIA, ATLAS data center map.")

# ================================================================ 7. Pipeline
elif page == "Data & pipeline":
    st.title("Data & pipeline")
    st.markdown("""
**One Run All rebuilds everything:**
`raw files (5 sources)` → **clean** → **load into PostgreSQL** → **cleaning round 2** (dedupe + recover locations) → **SQL views** → **EDA + regressions + models** → **this dashboard**
""")
    counts = results.get("db_row_counts", {})
    if counts:
        st.subheader("PostgreSQL tables")
        st.dataframe(pd.DataFrame({"Table": list(counts), "Rows": list(counts.values())}), hide_index=True)
    ba = read_csv("state_counts_before_after.csv")
    if ba is not None:
        st.subheader("Cleaning round 2: data centers per state, before vs. after")
        ba = ba.rename(columns={"state_code": "State", "before": "Before", "after": "After", "change_%": "Change %"})
        st.dataframe(ba.sort_values("Before", ascending=False).head(15), hide_index=True)
        note("After removing about 6,350 duplicate listings and recovering about 5,400 locations from facility names. "
             "The changes are uneven across states, so cleaning matters for the results.")
    st.subheader("Sources")
    st.markdown("""
- **ATLAS global data center map** (github.com/Ringmast4r/Global-Data-Center-Map): facility names, companies, locations
- **U.S. Energy Information Administration**: monthly price, revenue, sales and customers by state and sector, 2001–2026
- **Eurostat nrg_pc_204**: household electricity prices for European countries, twice a year
- **Our World in Data (Ember, Energy Institute)**: electricity demand and population by country
- **World Bank**: GDP and inflation
""")
