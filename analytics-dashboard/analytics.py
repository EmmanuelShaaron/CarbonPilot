"""Pandas transformations for CarbonPilot analytics. No database writes."""
from __future__ import annotations

import pandas as pd


def prepare_product_allocations(product_rows: pd.DataFrame) -> pd.DataFrame:
    """
    Allocate each reporting period's existing total emissions to products
    in proportion to the saved product machine-hours.

    This mirrors the allocation rule used by the existing CarbonPilot product
    calculation flow. It does not create or save new calculation records.
    """
    columns = [
        "product_id", "product_name", "unit", "reporting_period_id",
        "report_year", "report_month", "production_quantity",
        "machine_hours", "allocated_emissions_kg", "emissions_per_unit_kg",
    ]
    if product_rows.empty:
        return pd.DataFrame(columns=columns)

    df = product_rows.copy()
    needed = {
        "product_id", "product_name", "reporting_period_id",
        "machine_hours", "production_quantity", "period_emissions_kg",
    }
    if not needed.issubset(df.columns):
        return pd.DataFrame(columns=columns)

    df = df.dropna(subset=[
        "reporting_period_id", "machine_hours", "production_quantity",
        "period_emissions_kg",
    ]).copy()

    for col in ("machine_hours", "production_quantity", "period_emissions_kg"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=[
        "machine_hours", "production_quantity", "period_emissions_kg"
    ])
    df = df[df["machine_hours"] > 0].copy()

    if df.empty:
        return pd.DataFrame(columns=columns)

    total_hours = df.groupby("reporting_period_id")["machine_hours"].transform("sum")
    valid = total_hours > 0
    df = df.loc[valid].copy()
    total_hours = total_hours.loc[valid]

    df["allocated_emissions_kg"] = (
        df["period_emissions_kg"] * df["machine_hours"] / total_hours
    )
    df["emissions_per_unit_kg"] = (
        df["allocated_emissions_kg"] / df["production_quantity"].where(
            df["production_quantity"] > 0
        )
    )

    for col in columns:
        if col not in df:
            df[col] = pd.NA
    return df[columns]


def monthly_summary(periods: pd.DataFrame) -> pd.DataFrame:
    if periods.empty:
        return pd.DataFrame()
    group_cols = ["report_year", "report_month"]
    monthly = (
        periods.groupby(group_cols, as_index=False)
        .agg(
            total_emissions_kg=("total_emissions_kg", "sum"),
            electricity_emissions_kg=("electricity_emissions_kg", "sum"),
            diesel_emissions_kg=("diesel_emissions_kg", "sum"),
            electricity_kwh=("electricity_kwh", "sum"),
            diesel_litres=("diesel_litres", "sum"),
        )
    )
    monthly["period"] = pd.to_datetime(
        monthly["report_year"].astype(int).astype(str)
        + "-"
        + monthly["report_month"].astype(int).astype(str).str.zfill(2)
        + "-01",
        errors="coerce",
    )
    monthly = monthly.sort_values("period")
    monthly["mom_change_pct"] = monthly["total_emissions_kg"].pct_change() * 100
    return monthly


def source_summary(periods: pd.DataFrame) -> pd.DataFrame:
    if periods.empty:
        return pd.DataFrame(columns=["source", "emissions_kg", "share_pct"])
    electricity = float(periods["electricity_emissions_kg"].sum())
    diesel = float(periods["diesel_emissions_kg"].sum())
    total = electricity + diesel
    rows = [
        {"source": "Electricity", "emissions_kg": electricity},
        {"source": "Diesel", "emissions_kg": diesel},
    ]
    result = pd.DataFrame(rows)
    result["share_pct"] = result["emissions_kg"] / total * 100 if total else 0.0
    return result


def product_summary(allocations: pd.DataFrame) -> pd.DataFrame:
    if allocations.empty:
        return pd.DataFrame()
    result = (
        allocations.groupby(["product_name", "unit"], as_index=False)
        .agg(
            allocated_emissions_kg=("allocated_emissions_kg", "sum"),
            production_quantity=("production_quantity", "sum"),
            machine_hours=("machine_hours", "sum"),
        )
    )
    result["emissions_per_unit_kg"] = (
        result["allocated_emissions_kg"]
        / result["production_quantity"].where(result["production_quantity"] > 0)
    )
    total = result["allocated_emissions_kg"].sum()
    result["contribution_pct"] = (
        result["allocated_emissions_kg"] / total * 100 if total else 0.0
    )
    return result.sort_values("allocated_emissions_kg", ascending=False)


def reduction_scenarios(periods: pd.DataFrame, electricity_pct: float, diesel_pct: float):
    """Return transparent, user-selected what-if scenarios; nothing is persisted."""
    if periods.empty:
        electricity = diesel = 0.0
    else:
        electricity = float(periods["electricity_emissions_kg"].sum())
        diesel = float(periods["diesel_emissions_kg"].sum())

    scenarios = [
        ("Baseline", 0.0, 0.0),
        ("Electricity focused", electricity_pct, 0.0),
        ("Diesel focused", 0.0, diesel_pct),
        ("Combined target", electricity_pct, diesel_pct),
    ]
    rows = []
    baseline = electricity + diesel
    for name, e_pct, d_pct in scenarios:
        projected = electricity * (1 - e_pct / 100) + diesel * (1 - d_pct / 100)
        saved = baseline - projected
        rows.append({
            "scenario": name,
            "projected_emissions_kg": projected,
            "potential_savings_kg": saved,
            "reduction_pct": saved / baseline * 100 if baseline else 0.0,
        })
    return pd.DataFrame(rows)


def build_insights(periods: pd.DataFrame, products: pd.DataFrame) -> list[str]:
    if periods.empty:
        return ["No reporting-period records match the selected filters."]

    insights = []
    total = float(periods["total_emissions_kg"].sum())
    if total <= 0:
        insights.append("Recorded emissions are zero for the selected records.")
    else:
        sources = source_summary(periods)
        dominant = sources.sort_values("emissions_kg", ascending=False).iloc[0]
        insights.append(
            f'{dominant["source"]} is the largest source, contributing '
            f'{dominant["share_pct"]:.1f}% of selected emissions.'
        )

    months = monthly_summary(periods)
    if len(months) >= 2:
        first = float(months.iloc[0]["total_emissions_kg"])
        last = float(months.iloc[-1]["total_emissions_kg"])
        if first > 0:
            change = (last - first) / first * 100
            direction = "increased" if change > 0 else "decreased"
            insights.append(
                f"Emissions {direction} by {abs(change):.1f}% between "
                f"{months.iloc[0]['period']:%b %Y} and {months.iloc[-1]['period']:%b %Y}."
            )
    else:
        insights.append("Only one reporting month is available; monthly trend conclusions need more history.")

    if products.empty:
        insights.append("No valid product machine-hour allocation records are available for this selection.")
    else:
        summary = product_summary(products)
        if not summary.empty:
            top = summary.iloc[0]
            insights.append(
                f'{top["product_name"]} has the highest allocated product footprint '
                f'({top["allocated_emissions_kg"]:,.2f} kg CO₂e).'
            )
    return insights
