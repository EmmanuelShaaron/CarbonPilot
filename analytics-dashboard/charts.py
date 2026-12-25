"""Plotly visualizations for the CarbonPilot dashboard."""
import plotly.express as px
import plotly.graph_objects as go

PALETTE = ["#176B50", "#77B99A", "#E0A33A", "#5B83A6", "#B6D7C4"]


def apply_layout(fig, height=360):
    fig.update_layout(
        template="plotly_white",
        height=height,
        colorway=PALETTE,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Arial, sans-serif", "color": "#294238"},
        margin={"l": 18, "r": 18, "t": 55, "b": 18},
        legend_title_text="",
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#EAF0EC", zeroline=False)
    return fig


def emissions_trend(monthly):
    if monthly.empty:
        return None
    fig = px.line(
        monthly, x="period", y="total_emissions_kg", markers=True,
        title="Monthly CO₂e emissions",
        labels={"period": "Month", "total_emissions_kg": "kg CO₂e"},
    )
    return apply_layout(fig)


def consumption_chart(monthly, column, title, unit):
    if monthly.empty:
        return None
    fig = px.bar(
        monthly, x="period", y=column, title=title,
        labels={"period": "Month", column: unit},
    )
    return apply_layout(fig)


def source_donut(source):
    if source.empty:
        return None
    fig = px.pie(
        source, names="source", values="emissions_kg",
        hole=0.62, title="Emission contribution by source",
    )
    return apply_layout(fig)


def source_stacked(monthly):
    if monthly.empty:
        return None
    fig = go.Figure()
    fig.add_bar(
        x=monthly["period"], y=monthly["electricity_emissions_kg"],
        name="Electricity",
    )
    fig.add_bar(
        x=monthly["period"], y=monthly["diesel_emissions_kg"],
        name="Diesel",
    )
    fig.update_layout(
        barmode="stack", title="Electricity vs diesel emissions",
        xaxis_title="Month", yaxis_title="kg CO₂e",
    )
    return apply_layout(fig)


def product_bar(summary):
    if summary.empty:
        return None
    fig = px.bar(
        summary.sort_values("allocated_emissions_kg"),
        x="allocated_emissions_kg", y="product_name",
        orientation="h", title="Product-wise allocated emissions",
        labels={
            "allocated_emissions_kg": "Allocated kg CO₂e",
            "product_name": "Product",
        },
        hover_data=["contribution_pct", "emissions_per_unit_kg"],
    )
    return apply_layout(fig, max(360, 70 + len(summary) * 34))


def scenario_bar(scenarios):
    if scenarios.empty:
        return None
    fig = px.bar(
        scenarios, x="scenario", y="projected_emissions_kg",
        color="scenario", title="Baseline vs projected emissions",
        labels={
            "scenario": "Scenario",
            "projected_emissions_kg": "Projected kg CO₂e",
        },
    )
    return apply_layout(fig)
