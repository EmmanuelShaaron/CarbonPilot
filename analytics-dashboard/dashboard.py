"""Standalone CarbonPilot Sustainability Intelligence Dashboard."""
from __future__ import annotations

import streamlit as st
import pandas as pd

from database_reader import load_dashboard_data, get_database_path
from analytics import (
    prepare_product_allocations, monthly_summary, source_summary,
    product_summary, reduction_scenarios, build_insights,
)
from charts import (
    emissions_trend, consumption_chart, source_donut,
    source_stacked, product_bar, scenario_bar,
)

st.set_page_config(
    page_title="CarbonPilot | Sustainability Intelligence",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
.stApp { background: #F5F8F6; }
[data-testid="stSidebar"] { background: #123D32; }
[data-testid="stSidebar"] * { color: #F3FAF5 !important; }
.block-container { max-width: 1480px; padding-top: 1.6rem; }
h1,h2,h3 { color: #123D32; }
[data-testid="stMetric"] {
  background: #FFFFFF; border: 1px solid #E1EBE5;
  border-radius: 13px; padding: 14px 17px;
}
[data-testid="stPlotlyChart"] {
  background: #FFFFFF; border: 1px solid #E1EBE5;
  border-radius: 13px; padding: 7px;
}
</style>
""", unsafe_allow_html=True)

st.title("🌿 CarbonPilot Sustainability Intelligence")
st.caption("Standalone analytics extension · Existing CarbonPilot records · Read-only access")

if "refresh_counter" not in st.session_state:
    st.session_state.refresh_counter = 0

with st.sidebar:
    st.markdown("## CarbonPilot")
    st.caption("Sustainability Intelligence")
    if st.button("↻ Refresh data", use_container_width=True):
        st.cache_data.clear()
        st.session_state.refresh_counter += 1
        st.rerun()
    page = st.radio(
        "DASHBOARD",
        [
            "Carbon Intelligence Overview",
            "Monthly Trends",
            "Emission Source Analysis",
            "Product Carbon Footprint",
            "Carbon Reduction Analytics",
            "Sustainability Insights",
        ],
    )
    st.divider()
    st.caption("SQLite read-only connection")
    st.caption(get_database_path().name)

@st.cache_data(ttl=30, show_spinner="Reading CarbonPilot records...")
def get_data(_refresh_counter):
    return load_dashboard_data()

try:
    periods, product_rows, companies, table_names = get_data(st.session_state.refresh_counter)
except Exception as exc:
    st.error(f"Could not read the CarbonPilot database: {exc}")
    st.info(
        "Confirm that your existing database is at `instance/carbonpilot.db`. "
        "If it is elsewhere, set the CARBONPILOT_DB_PATH environment variable. "
        "This dashboard will not create a replacement database."
    )
    st.stop()

if periods.empty:
    st.warning("No saved reporting-period records were found. No sample emissions are generated.")
    st.stop()

# Global filters
with st.sidebar:
    company_names = ["All companies"] + sorted(companies["company_name"].dropna().unique().tolist())
    selected_company = st.selectbox("Company", company_names)
    available_years = sorted(periods["report_year"].dropna().astype(int).unique().tolist())
    selected_years = st.multiselect("Year", available_years, default=available_years)
    available_months = sorted(periods["report_month"].dropna().astype(int).unique().tolist())
    month_labels = {i: pd.Timestamp(2000, i, 1).strftime("%b") for i in available_months}
    selected_month_labels = st.multiselect(
        "Month", list(month_labels.values()), default=list(month_labels.values())
    )
    selected_months = [m for m, label in month_labels.items() if label in selected_month_labels]

filtered = periods.copy()
if selected_company != "All companies":
    filtered = filtered[filtered["company_name"] == selected_company]
if selected_years:
    filtered = filtered[filtered["report_year"].isin(selected_years)]
if selected_months:
    filtered = filtered[filtered["report_month"].isin(selected_months)]

if filtered.empty:
    st.warning("No records match the selected filters.")
    st.stop()

period_ids = filtered["reporting_period_id"].tolist()
selected_product_rows = product_rows[
    product_rows["reporting_period_id"].isin(period_ids)
].copy()
if selected_company != "All companies":
    selected_product_rows = selected_product_rows[
        selected_product_rows["company_id"] == int(
            companies.loc[companies["company_name"] == selected_company, "company_id"].iloc[0]
        )
    ]

allocations = prepare_product_allocations(selected_product_rows)
monthly = monthly_summary(filtered)
sources = source_summary(filtered)
products = product_summary(allocations)

total_kg = float(filtered["total_emissions_kg"].sum())
electricity_kg = float(filtered["electricity_emissions_kg"].sum())
diesel_kg = float(filtered["diesel_emissions_kg"].sum())
electricity_kwh = float(filtered["electricity_kwh"].sum())
diesel_litres = float(filtered["diesel_litres"].sum())

st.caption(
    f"{len(filtered):,} reporting period(s) · "
    f"{filtered['company_name'].nunique()} company/companies · "
    f"{monthly.shape[0]} distinct month(s) in selected data"
)

if page == "Carbon Intelligence Overview":
    st.subheader("Carbon Intelligence Overview")
    c = st.columns(4)
    c[0].metric("Total CO₂e", f"{total_kg:,.2f} kg")
    c[1].metric("Electricity emissions", f"{electricity_kg:,.2f} kg")
    c[2].metric("Diesel emissions", f"{diesel_kg:,.2f} kg")
    c[3].metric("Products allocated", f"{allocations['product_id'].nunique() if not allocations.empty else 0:,}")
    c = st.columns(3)
    c[0].metric("Electricity consumption", f"{electricity_kwh:,.2f} kWh")
    c[1].metric("Diesel consumption", f"{diesel_litres:,.2f} L")
    c[2].metric("Reporting periods", f"{len(filtered):,}")

    left, right = st.columns(2)
    with left:
        fig = emissions_trend(monthly)
        if fig and len(monthly) >= 2:
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("At least two distinct months are needed for a trend chart.")
    with right:
        fig = source_donut(sources)
        if fig:
            st.plotly_chart(fig, use_container_width=True)
    if not allocations.empty:
        allocated = float(allocations["allocated_emissions_kg"].sum())
        st.metric("Product-allocated emissions", f"{allocated:,.2f} kg CO₂e")
        if abs(allocated - total_kg) > max(0.02, total_kg * 0.0001):
            st.warning(
                "Product allocation does not fully reconcile to factory emissions. "
                "Some periods may lack valid product records or positive total machine hours."
            )
    else:
        st.info("No valid saved product machine-hour allocations are available.")

    st.download_button(
        "Export filtered reporting records",
        filtered.to_csv(index=False).encode("utf-8-sig"),
        "carbonpilot_reporting_records.csv",
        "text/csv",
    )

elif page == "Monthly Trends":
    st.subheader("Monthly Trends")
    if len(monthly) < 2:
        st.info("More than one distinct reporting month is required for historical trend comparisons.")
    else:
        fig = emissions_trend(monthly)
        if fig:
            st.plotly_chart(fig, use_container_width=True)
    left, right = st.columns(2)
    with left:
        fig = consumption_chart(monthly, "electricity_kwh", "Electricity consumption", "kWh")
        if fig:
            st.plotly_chart(fig, use_container_width=True)
    with right:
        fig = consumption_chart(monthly, "diesel_litres", "Diesel consumption", "Litres")
        if fig:
            st.plotly_chart(fig, use_container_width=True)
    fig = source_stacked(monthly)
    if fig:
        st.plotly_chart(fig, use_container_width=True)
    display = monthly.rename(columns={
        "period": "Month",
        "total_emissions_kg": "Total emissions (kg CO₂e)",
        "mom_change_pct": "MoM change (%)",
        "electricity_kwh": "Electricity (kWh)",
        "diesel_litres": "Diesel (L)",
    })
    st.dataframe(display, use_container_width=True, hide_index=True)
    st.download_button(
        "Export monthly trends CSV", monthly.to_csv(index=False).encode("utf-8-sig"),
        "carbonpilot_monthly_trends.csv", "text/csv",
    )

elif page == "Emission Source Analysis":
    st.subheader("Emission Source Analysis")
    left, right = st.columns(2)
    with left:
        fig = source_donut(sources)
        if fig:
            st.plotly_chart(fig, use_container_width=True)
    with right:
        if not sources.empty:
            import plotly.express as px
            fig = px.bar(
                sources, x="source", y="emissions_kg", color="source",
                title="Emissions by source",
                labels={"source": "Source", "emissions_kg": "kg CO₂e"},
                hover_data=["share_pct"],
            )
            st.plotly_chart(fig, use_container_width=True)
    st.dataframe(
        sources.rename(columns={
            "source": "Source", "emissions_kg": "Emissions (kg CO₂e)",
            "share_pct": "Contribution (%)",
        }),
        use_container_width=True, hide_index=True,
    )
    st.download_button(
        "Export source analysis CSV", sources.to_csv(index=False).encode("utf-8-sig"),
        "carbonpilot_source_analysis.csv", "text/csv",
    )

elif page == "Product Carbon Footprint":
    st.subheader("Product Carbon Footprint")
    if products.empty:
        st.info("No complete product production records are available for these filters.")
    else:
        choices = sorted(products["product_name"].dropna().unique().tolist())
        selected_products = st.multiselect("Filter products", choices, default=choices)
        product_view = products[products["product_name"].isin(selected_products)]
        fig = product_bar(product_view)
        if fig:
            st.plotly_chart(fig, use_container_width=True)
        st.dataframe(
            product_view.rename(columns={
                "product_name": "Product", "unit": "Unit",
                "allocated_emissions_kg": "Allocated emissions (kg CO₂e)",
                "production_quantity": "Production quantity",
                "machine_hours": "Machine hours",
                "emissions_per_unit_kg": "kg CO₂e per unit",
                "contribution_pct": "Contribution (%)",
            }),
            use_container_width=True, hide_index=True,
        )
        st.caption(
            "Product emissions are allocated in memory using saved machine-hour proportions. "
            "They are not separately stored calculation results."
        )
        st.download_button(
            "Export product footprint CSV",
            product_view.to_csv(index=False).encode("utf-8-sig"),
            "carbonpilot_product_footprint.csv", "text/csv",
        )

elif page == "Carbon Reduction Analytics":
    st.subheader("Carbon Reduction Analytics")
    st.caption("Hypothetical what-if scenarios. These values are not measured reductions and are not saved.")
    left, right = st.columns(2)
    with left:
        electricity_cut = st.slider("Electricity reduction target (%)", 0, 100, 20)
    with right:
        diesel_cut = st.slider("Diesel reduction target (%)", 0, 100, 10)
    scenarios = reduction_scenarios(filtered, electricity_cut, diesel_cut)
    fig = scenario_bar(scenarios)
    if fig:
        st.plotly_chart(fig, use_container_width=True)
    combined = scenarios.iloc[-1]
    c = st.columns(3)
    c[0].metric("Potential savings", f"{combined['potential_savings_kg']:,.2f} kg")
    c[1].metric("Overall reduction", f"{combined['reduction_pct']:.2f}%")
    c[2].metric("Projected emissions", f"{combined['projected_emissions_kg']:,.2f} kg")
    st.dataframe(scenarios, use_container_width=True, hide_index=True)
    st.download_button(
        "Export reduction scenarios CSV",
        scenarios.to_csv(index=False).encode("utf-8-sig"),
        "carbonpilot_reduction_scenarios.csv", "text/csv",
    )

elif page == "Sustainability Insights":
    st.subheader("Sustainability Insights")
    for insight in build_insights(filtered, allocations):
        st.info(insight)
    st.markdown("#### Data coverage")
    coverage = pd.DataFrame([
        {"Metric": "Reporting periods", "Count": len(filtered)},
        {"Metric": "Distinct years", "Count": filtered["report_year"].nunique()},
        {"Metric": "Distinct months", "Count": monthly.shape[0]},
        {"Metric": "Products with valid allocations",
         "Count": allocations["product_id"].nunique() if not allocations.empty else 0},
    ])
    st.dataframe(coverage, use_container_width=True, hide_index=True)

st.divider()
st.caption(
    "CarbonPilot Sustainability Intelligence · Read-only analytics extension. "
    "Emissions use the factors saved with each reporting period. "
    "Results are estimates under the application's existing methodology, not a certified carbon audit."
)
