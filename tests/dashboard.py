"""
CarbonPilot Sustainability Intelligence Dashboard
Standalone Streamlit analytics. Reads CarbonPilot SQLite data in read-only mode.
Run: streamlit run analytics_dashboard/dashboard.py --server.port 8501
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "instance" / "carbonpilot.db"
DB_PATH = Path(os.environ.get("CARBONPILOT_DB_PATH", str(DEFAULT_DB))).expanduser()
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
GREEN = "#1F7A57"
DARK = "#123D32"
MINT = "#DDF2E7"
AMBER = "#D99A32"
RED = "#C65B52"
PLOT = dict(
    template="plotly_white",
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Inter, Arial, sans-serif", color="#31443B"),
    margin=dict(l=16, r=16, t=48, b=16),
    colorway=[GREEN, "#78B99A", AMBER, "#567C9B", "#A8C9B7"]
)

st.set_page_config(
    page_title="CarbonPilot | Sustainability Intelligence",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
:root { --forest:#123D32; --green:#1F7A57; --muted:#718078; }
.stApp { background: #F5F8F6; }
[data-testid="stSidebar"] { background: #10392F; }
[data-testid="stSidebar"] * { color: #F2FAF5 !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] label {
  padding: .42rem .55rem; border-radius: .55rem;
}
h1,h2,h3 { color: var(--forest); letter-spacing:-.025em; }
.block-container { padding-top: 1.65rem; max-width: 1500px; }
[data-testid="stMetric"] {
  background: white; border: 1px solid #E4ECE7; border-radius: 14px;
  padding: 16px 18px; box-shadow: 0 3px 14px rgba(20,60,44,.035);
}
[data-testid="stMetricLabel"] { color:#718078; font-size:.82rem; }
[data-testid="stMetricValue"] { color:#123D32; font-weight:700; }
div[data-testid="stPlotlyChart"] {
  background:white; border:1px solid #E4ECE7; border-radius:14px;
  padding:8px;
}
div[data-testid="stDataFrame"] {
  border:1px solid #E4ECE7; border-radius:12px; overflow:hidden;
}
div.stButton > button, div.stDownloadButton > button {
  border-radius:9px; border:1px solid #CFE1D7;
}
.small-muted { color:#718078; font-size:.86rem; }
.kicker { color:#5E8F76; font-size:.74rem; font-weight:700; letter-spacing:.12em; }
</style>
""", unsafe_allow_html=True)


def read_only_connection(path: Path) -> sqlite3.Connection:
    """Open an existing SQLite database with SQLite's read-only URI mode."""
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(
            f"Database not found at {path}. Set CARBONPILOT_DB_PATH to the "
            "existing CarbonPilot database file."
        )
    uri = f"file:{quote(str(path.resolve()))}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn


def inspect_schema(conn: sqlite3.Connection) -> set[str]:
    names = {
        row["name"] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    required = {"companies", "reporting_periods", "products", "product_records"}
    missing = required - names
    if missing:
        raise RuntimeError(
            "Database schema differs from the inspected CarbonPilot schema. "
            f"Missing tables: {', '.join(sorted(missing))}"
        )
    return names


@st.cache_data(ttl=30, show_spinner=False)
def load_data(db_path: str, refresh_key: int = 0):
    conn = read_only_connection(Path(db_path))
    try:
        tables = inspect_schema(conn)
        periods = pd.read_sql_query("""
            SELECT
                rp.id AS reporting_period_id,
                rp.company_id,
                c.company_name,
                c.industry,
                c.city,
                c.state,
                rp.report_month,
                rp.report_year,
                rp.electricity_kwh,
                rp.diesel_litres,
                rp.electricity_factor,
                rp.diesel_factor,
                rp.methodology_note,
                rp.created_at,
                rp.electricity_kwh * rp.electricity_factor
                    AS electricity_emissions_kg,
                rp.diesel_litres * rp.diesel_factor
                    AS diesel_emissions_kg,
                (rp.electricity_kwh * rp.electricity_factor
                    + rp.diesel_litres * rp.diesel_factor)
                    AS total_emissions_kg
            FROM reporting_periods rp
            JOIN companies c ON c.id = rp.company_id
            ORDER BY rp.report_year, rp.report_month
        """, conn)
        products = pd.read_sql_query("""
            SELECT
                p.id AS product_id,
                p.company_id,
                p.product_name,
                p.unit,
                pr.id AS reporting_period_id,
                rp.report_month,
                rp.report_year,
                pr.production_quantity,
                pr.machine_hours,
                (rp.electricity_kwh * rp.electricity_factor
                    + rp.diesel_litres * rp.diesel_factor)
                    AS period_emissions_kg
            FROM products p
            LEFT JOIN product_records pr ON pr.product_id = p.id
            LEFT JOIN reporting_periods rp
                ON rp.id = pr.reporting_period_id
                AND rp.company_id = p.company_id
            ORDER BY rp.report_year, rp.report_month, p.product_name
        """, conn)
        companies = pd.read_sql_query("""
            SELECT id AS company_id, company_name, industry, city, state
            FROM companies ORDER BY company_name
        """, conn)

        # Mirror the existing calculations.py machine-hour proportional allocation.
        valid = products.dropna(
            subset=["reporting_period_id", "production_quantity", "machine_hours"]
        ).copy()
        valid["allocated_emissions_kg"] = pd.NA
        valid["emissions_per_unit_kg"] = pd.NA
        if not valid.empty:
            total_hours = valid.groupby("reporting_period_id")["machine_hours"].transform("sum")
            mask = total_hours > 0
            valid.loc[mask, "allocated_emissions_kg"] = (
                valid.loc[mask, "period_emissions_kg"]
                * valid.loc[mask, "machine_hours"] / total_hours[mask]
            )
            valid.loc[mask, "emissions_per_unit_kg"] = (
                valid.loc[mask, "allocated_emissions_kg"]
                / valid.loc[mask, "production_quantity"]
            )
        return periods, valid, companies, sorted(tables)
    finally:
        conn.close()


def money_kg(value):
    return f"{value:,.2f} kg" if pd.notna(value) else "—"


def filtered_periods(df, years, months, company_id):
    out = df.copy()
    if company_id != "All companies":
        out = out[out.company_id == company_id]
    if years:
        out = out[out.report_year.isin(years)]
    if months:
        out = out[out.report_month.isin(months)]
    return out


def safe_mom(df: pd.DataFrame):
    monthly = (df.groupby(["report_year", "report_month"], as_index=False)
                 .agg(total_emissions_kg=("total_emissions_kg", "sum"),
                      electricity_kwh=("electricity_kwh", "sum"),
                      diesel_litres=("diesel_litres", "sum"),
                      electricity_emissions_kg=("electricity_emissions_kg", "sum"),
                      diesel_emissions_kg=("diesel_emissions_kg", "sum")))
    monthly["period"] = pd.to_datetime(
        monthly.report_year.astype(str) + "-" +
        monthly.report_month.astype(str).str.zfill(2) + "-01"
    )
    monthly = monthly.sort_values("period")
    monthly["mom_change_pct"] = monthly.total_emissions_kg.pct_change() * 100
    return monthly


def chart(fig, height=340):
    fig.update_layout(**PLOT, height=height)
    fig.update_xaxes(showgrid=False, linecolor="#E6EEE9")
    fig.update_yaxes(gridcolor="#EDF2EF", zeroline=False)
    st.plotly_chart(fig, use_container_width=True, config={"displaylogo": False})


def export_csv(df: pd.DataFrame, label: str, key: str):
    st.download_button(
        f"Download {label} CSV",
        data=df.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"carbonpilot_{key}.csv",
        mime="text/csv",
        use_container_width=False,
    )


st.sidebar.markdown("<div class='kicker'>CARBON INTELLIGENCE PLATFORM</div>", unsafe_allow_html=True)
st.sidebar.title("CarbonPilot")
st.sidebar.caption("Sustainability Intelligence")
page = st.sidebar.radio(
    "NAVIGATION",
    ["Carbon Intelligence Overview", "Monthly Trends",
     "Emission Source Analysis", "Product Carbon Footprint",
     "Carbon Reduction Analytics", "Sustainability Insights"],
)
st.sidebar.divider()

if "refresh_key" not in st.session_state:
    st.session_state.refresh_key = 0
if st.sidebar.button("↻ Refresh data", use_container_width=True):
    st.session_state.refresh_key += 1
    st.cache_data.clear()
    st.rerun()

st.sidebar.caption("Database access: SQLite read-only")
st.sidebar.caption(f"Source: `{DB_PATH.name}`")

st.title("Sustainability Intelligence")
st.markdown(
    "<div class='small-muted'>Operational carbon performance · "
    "Evidence-led analysis from saved CarbonPilot records</div>",
    unsafe_allow_html=True,
)

try:
    periods, product_allocations, companies, table_names = load_data(
        str(DB_PATH), st.session_state.refresh_key
    )
except Exception as exc:
    st.error(f"Unable to load CarbonPilot records: {exc}")
    st.info(
        "Place the existing database at `instance/carbonpilot.db`, or set "
        "`CARBONPILOT_DB_PATH` to its full path. The dashboard will not create "
        "a replacement database or initialise tables."
    )
    st.stop()

if periods.empty:
    st.warning("No reporting-period records are available yet. Add records through the existing CarbonPilot Flask application.")
    st.caption("The dashboard is connected in read-only mode; no demo or synthetic values are displayed.")
    st.stop()

company_options = {"All companies": "All companies"}
company_options.update({
    row.company_name: int(row.company_id)
    for row in companies.itertuples(index=False)
})
selected_company_label = st.sidebar.selectbox("Company", list(company_options))
selected_company = company_options[selected_company_label]

years_available = sorted(periods.report_year.dropna().astype(int).unique())
months_available = sorted(periods.report_month.dropna().astype(int).unique())
selected_years = st.sidebar.multiselect("Year", years_available, default=years_available)
month_labels = {i: MONTH_NAMES[i-1] for i in months_available if 1 <= i <= 12}
selected_month_labels = st.sidebar.multiselect(
    "Month", list(month_labels.values()), default=list(month_labels.values())
)
selected_months = [m for m, label in month_labels.items() if label in selected_month_labels]

filtered = filtered_periods(periods, selected_years, selected_months, selected_company)
alloc = product_allocations.copy()
if selected_company != "All companies":
    alloc = alloc[alloc.company_id == selected_company]
if selected_years:
    alloc = alloc[alloc.report_year.isin(selected_years)]
if selected_months:
    alloc = alloc[alloc.report_month.isin(selected_months)]

if filtered.empty:
    st.warning("No records match the selected company, year and month filters.")
    st.stop()

total = float(filtered.total_emissions_kg.sum())
electricity = float(filtered.electricity_emissions_kg.sum())
diesel = float(filtered.diesel_emissions_kg.sum())
electricity_kwh = float(filtered.electricity_kwh.sum())
diesel_litres = float(filtered.diesel_litres.sum())
product_count = int(alloc.product_id.nunique()) if not alloc.empty else 0
monthly = safe_mom(filtered)
has_multi_month = len(monthly) >= 2

st.caption(
    f"Showing {len(filtered):,} saved reporting period(s) · "
    f"{filtered.company_name.nunique()} company/companies · "
    f"Latest data: {int(filtered.report_year.max())}-{int(filtered.loc[filtered.report_year.idxmax(),'report_month']):02d}"
)

if page == "Carbon Intelligence Overview":
    st.subheader("Carbon Intelligence Overview")
    st.caption("Aggregated actual records for the selected filters.")
    cols = st.columns(4)
    cols[0].metric("Total emissions", money_kg(total))
    cols[1].metric("Electricity emissions", money_kg(electricity))
    cols[2].metric("Diesel emissions", money_kg(diesel))
    cols[3].metric("Products with saved allocations", f"{product_count:,}")
    cols = st.columns(3)
    cols[0].metric("Electricity consumption", f"{electricity_kwh:,.2f} kWh")
    cols[1].metric("Diesel consumption", f"{diesel_litres:,.2f} L")
    cols[2].metric("Reporting periods", f"{len(filtered):,}")
    if not alloc.empty:
        alloc_total = float(alloc.allocated_emissions_kg.sum())
        st.markdown("#### Product allocation coverage")
        st.metric("Allocated product emissions", money_kg(alloc_total))
        if abs(alloc_total-total) > max(0.02, total*0.0001):
            st.warning(
                "Product allocations do not reconcile to the selected-period factory total. "
                "Check for reporting periods without production records or periods with zero total machine hours."
            )
    else:
        st.info("No saved product production allocations exist for this filter selection.")
    left, right = st.columns([1.4, 1])
    with left:
        if has_multi_month:
            fig = px.line(monthly, x="period", y="total_emissions_kg",
                          markers=True, labels={"period":"Month", "total_emissions_kg":"Emissions (kg CO₂e)"},
                          title="Emissions trajectory")
            chart(fig, 320)
        else:
            st.info("Add another reporting month to see an emissions trend.")
    with right:
        source = pd.DataFrame({"Source":["Electricity","Diesel"],
                               "Emissions (kg CO₂e)":[electricity,diesel]})
        chart(px.pie(source, names="Source", values="Emissions (kg CO₂e)",
                     hole=.68, title="Source contribution"), 320)
    export_csv(filtered, "filtered reporting records", "overview_records")

elif page == "Monthly Trends":
    st.subheader("Monthly Trends")
    if not has_multi_month:
        st.info("At least two distinct reporting months are required for trend and month-over-month analysis.")
    fig = px.line(monthly, x="period", y="total_emissions_kg", markers=True,
                  labels={"period":"Month","total_emissions_kg":"kg CO₂e"},
                  title="Monthly operational emissions")
    chart(fig)
    c1,c2 = st.columns(2)
    with c1:
        f=px.bar(monthly,x="period",y="electricity_kwh",
                 labels={"period":"Month","electricity_kwh":"kWh"},
                 title="Electricity consumption")
        chart(f)
    with c2:
        f=px.bar(monthly,x="period",y="diesel_litres",
                 labels={"period":"Month","diesel_litres":"Litres"},
                 title="Diesel consumption")
        chart(f)
    f=go.Figure()
    f.add_bar(x=monthly.period,y=monthly.electricity_emissions_kg,name="Electricity")
    f.add_bar(x=monthly.period,y=monthly.diesel_emissions_kg,name="Diesel")
    f.update_layout(barmode="stack",title="Monthly emissions by source",
                    xaxis_title="Month",yaxis_title="kg CO₂e")
    chart(f)
    st.markdown("#### Month-over-month comparison")
    st.dataframe(monthly[["period","total_emissions_kg","mom_change_pct",
                          "electricity_kwh","diesel_litres"]].rename(columns={
        "period":"Month","total_emissions_kg":"Emissions (kg CO₂e)",
        "mom_change_pct":"MoM change (%)","electricity_kwh":"Electricity (kWh)",
        "diesel_litres":"Diesel (L)"
    }),use_container_width=True,hide_index=True)
    export_csv(monthly,"monthly trends","monthly_trends")

elif page == "Emission Source Analysis":
    st.subheader("Emission Source Analysis")
    source = pd.DataFrame({
        "Source":["Electricity","Diesel"],
        "Emissions (kg CO₂e)":[electricity,diesel],
        "Consumption":[electricity_kwh,diesel_litres],
        "Unit":["kWh","L"],
    })
    source["Share (%)"] = source["Emissions (kg CO₂e)"] / total * 100 if total else 0
    c1,c2=st.columns([1,1.25])
    with c1:
        chart(px.pie(source,names="Source",values="Emissions (kg CO₂e)",
                     hole=.65,title="Share of operational emissions"),350)
    with c2:
        chart(px.bar(source,x="Source",y="Emissions (kg CO₂e)",
                     color="Source",title="Absolute source comparison",
                     hover_data=["Share (%)","Consumption","Unit"]),350)
    st.dataframe(source,use_container_width=True,hide_index=True)
    st.caption("Source emissions use each saved reporting period's own emission factors.")
    export_csv(source,"source analysis","source_analysis")

elif page == "Product Carbon Footprint":
    st.subheader("Product Carbon Footprint")
    if alloc.empty:
        st.info("No complete product production records are saved for the selected periods.")
    else:
        product_list=sorted(alloc.product_name.dropna().unique())
        chosen=st.multiselect("Products",product_list,default=product_list)
        view=alloc[alloc.product_name.isin(chosen)].copy()
        if view.empty:
            st.info("Choose at least one product to display.")
        else:
            # Aggregate historical allocations and quantities by product.
            summary=(view.groupby(["product_name","unit"],as_index=False)
                     .agg(allocated_emissions_kg=("allocated_emissions_kg","sum"),
                          quantity=("production_quantity","sum"),
                          machine_hours=("machine_hours","sum")))
            summary["kg_CO2e_per_unit"]=summary.allocated_emissions_kg/summary.quantity
            full_total=float(alloc.allocated_emissions_kg.sum())
            summary["Contribution (%)"]=summary.allocated_emissions_kg/full_total*100 if full_total else 0
            top=summary.sort_values("allocated_emissions_kg",ascending=False)
            chart(px.bar(top,x="allocated_emissions_kg",y="product_name",orientation="h",
                         color="allocated_emissions_kg",
                         labels={"allocated_emissions_kg":"Allocated emissions (kg CO₂e)",
                                 "product_name":"Product"},
                         title="Product-wise allocated emissions"),max(380,80+len(top)*35))
            chart(px.bar(top,x="product_name",y="kg_CO2e_per_unit",
                         color="product_name",
                         labels={"product_name":"Product","kg_CO2e_per_unit":"kg CO₂e per unit"},
                         title="Estimated emissions intensity by product"),340)
            st.dataframe(summary.sort_values("allocated_emissions_kg",ascending=False),
                         use_container_width=True,hide_index=True)
            st.caption(
                "Allocation is recomputed read-only from saved machine hours using the existing "
                "CarbonPilot allocation rule. Product emissions per unit are estimates under that rule."
            )
            export_csv(summary,"product footprint comparison","product_footprint")

elif page == "Carbon Reduction Analytics":
    st.subheader("Carbon Reduction Analytics")
    st.caption("Scenario estimates are calculated in memory using the same source emissions and reduction logic as CarbonPilot's existing simulator. Nothing is saved.")
    base_e=float(filtered.electricity_emissions_kg.sum())
    base_d=float(filtered.diesel_emissions_kg.sum())
    st.metric("Baseline emissions",money_kg(base_e+base_d))
    c1,c2=st.columns(2)
    with c1:
        e_pct=st.slider("Electricity reduction target (%)",0,100,20,1)
    with c2:
        d_pct=st.
