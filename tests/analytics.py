"""Pure analytics functions. No database writes occur in this module."""
from __future__ import annotations
import pandas as pd

def frame(rows):
    return pd.DataFrame(rows) if rows else pd.DataFrame()

def _number(row, key, default=0.0):
    try:
        value = row.get(key, default)
        return float(value) if value is not None else default
    except (TypeError, ValueError, AttributeError):
        return default

def prepare_periods(rows):
    df = frame(rows)
    if df.empty:
        return df
    # Column names reflect the existing CarbonPilot reporting_periods schema.
    for col in ("electricity_kwh", "electricity_factor", "diesel_litres", "diesel_factor"):
        if col not in df:
            df[col] = 0.0
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
    df["electricity_kg"] = df["electricity_kwh"] * df["electricity_factor"]
    df["diesel_kg"] = df["diesel_litres"] * df["diesel_factor"]
    df["total_kg"] = df["electricity_kg"] + df["diesel_kg"]
    if "month" in df:
        df["month_num"] = pd.to_numeric(df["month"], errors="coerce")
        df["period_label"] = df.apply(
            lambda r: f'{int(r["year"]):04d}-{int(r["month_num"]):02d}'
            if pd.notna(r.get("year")) and pd.notna(r.get("month_num")) else "Unknown", axis=1
        ) if "year" in df else df["month"].astype(str)
    elif "year" in df:
        df["period_label"] = df["year"].astype(str)
    else:
        df["period_label"] = "Period"
    return df

def allocate_products(periods, products, records):
    """Allocate each period's factory emissions by saved machine-hour share."""
    p = frame(periods)
    prod = frame(products)
    rec = frame(records)
    if p.empty or prod.empty or rec.empty:
        return pd.DataFrame(columns=["period_id", "product_id", "product_name", "allocated_kg"])
    if not {"id", "total_kg"}.issubset(p.columns):
        return pd.DataFrame(columns=["period_id", "product_id", "product_name", "allocated_kg"])
    if not {"id"}.issubset(prod.columns) or not {"reporting_period_id", "product_id", "machine_hours"}.issubset(rec.columns):
        return pd.DataFrame(columns=["period_id", "product_id", "product_name", "allocated_kg"])
    rec["machine_hours"] = pd.to_numeric(rec["machine_hours"], errors="coerce").fillna(0.0)
    rec = rec[rec["machine_hours"] > 0].copy()
    names = prod.set_index("id")["name"].to_dict() if "name" in prod else {}
    totals = rec.groupby("reporting_period_id")["machine_hours"].sum().to_dict()
    emissions = p.set_index("id")["total_kg"].to_dict()
    output = []
    for row in rec.to_dict("records"):
        period_id = row["reporting_period_id"]
        hours = totals.get(period_id, 0)
        if not hours:
            continue
        share = row["machine_hours"] / hours
        output.append({
            "period_id": period_id,
            "product_id": row["product_id"],
            "product_name": names.get(row["product_id"], f'Product {row["product_id"]}'),
            "machine_hours": row["machine_hours"],
            "allocated_kg": emissions.get(period_id, 0.0) * share,
        })
    return pd.DataFrame(output)

def kpis(periods):
    if periods.empty:
        return {"total_tonnes": 0.0, "electricity_tonnes": 0.0, "diesel_tonnes": 0.0, "periods": 0}
    return {
        "total_tonnes": periods["total_kg"].sum() / 1000,
        "electricity_tonnes": periods["electricity_kg"].sum() / 1000,
        "diesel_tonnes": periods["diesel_kg"].sum() / 1000,
        "periods": len(periods),
    }

def build_insights(periods):
    if periods.empty:
        return ["No reporting-period data is available yet."]
    total = periods["total_kg"].sum()
    if total <= 0:
        return ["Recorded emissions are zero for the selected filters."]
    insights = []
    for label, col in (("Electricity", "electricity_kg"), ("Diesel", "diesel_kg")):
        share = periods[col].sum() / total * 100
        insights.append(f"{label} accounts for {share:.1f}% of recorded emissions.")
    if len(periods) >= 2:
        ordered = periods.sort_values("period_label")
        first, last = ordered.iloc[0]["total_kg"], ordered.iloc[-1]["total_kg"]
        if first > 0:
            change = (last - first) / first * 100
            direction = "increased" if change > 0 else "decreased"
            insights.append(f"Emissions {direction} by {abs(change):.1f}% between the earliest and latest selected periods.")
    return insights
