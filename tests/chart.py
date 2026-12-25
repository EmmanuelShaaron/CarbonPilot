"""Plotly chart helpers."""
import plotly.express as px

def monthly_trend(df):
    if df.empty:
        return None
    grouped = df.groupby("period_label", as_index=False)[["electricity_kg", "diesel_kg", "total_kg"]].sum()
    long = grouped.melt(id_vars="period_label", value_vars=["electricity_kg", "diesel_kg"],
                        var_name="source", value_name="emissions_kg")
    long["source"] = long["source"].map({"electricity_kg": "Electricity", "diesel_kg": "Diesel"})
    return px.bar(long, x="period_label", y="emissions_kg", color="source",
                  title="Monthly emissions by source", labels={"period_label": "Reporting period", "emissions_kg": "kg CO₂e"})

def source_donut(df):
    if df.empty:
        return None
    values = {"Electricity": df["electricity_kg"].sum(), "Diesel": df["diesel_kg"].sum()}
    return px.pie(names=list(values), values=list(values.values()), hole=0.58, title="Emissions by source")

def product_chart(df):
    if df.empty:
        return None
    grouped = df.groupby("product_name", as_index=False)["allocated_kg"].sum().sort_values("allocated_kg", ascending=False)
    return px.bar(grouped, x="product_name", y="allocated_kg", title="Allocated product footprint",
                  labels={"product_name": "Product", "allocated_kg": "Allocated kg CO₂e"})
