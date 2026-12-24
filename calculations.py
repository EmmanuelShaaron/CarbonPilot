
"""
CarbonPilot Carbon Calculation Engine

Calculates selected factory emissions, allocates emissions
to products using machine hours, and simulates reductions.
"""

# Proposed prototype emission factors
DEFAULT_ELECTRICITY_FACTOR = 0.675  # kg CO2 per kWh
DEFAULT_DIESEL_FACTOR = 2.68       # kg CO2 per litre


def calculate_emissions(
    electricity_kwh,
    diesel_litres,
    electricity_factor=DEFAULT_ELECTRICITY_FACTOR,
    diesel_factor=DEFAULT_DIESEL_FACTOR
):
    """
    Calculate factory emissions from electricity and diesel.

    Returns emissions in kg CO2.
    """

    values = [
        electricity_kwh,
        diesel_litres,
        electricity_factor,
        diesel_factor
    ]

    if any(value is None for value in values):
        raise ValueError("All calculation values are required.")

    if any(value < 0 for value in values):
        raise ValueError("Values cannot be negative.")

    electricity_emissions = electricity_kwh * electricity_factor
    diesel_emissions = diesel_litres * diesel_factor

    total_emissions = electricity_emissions + diesel_emissions

    return {
        "electricity_emissions": round(electricity_emissions, 2),
        "diesel_emissions": round(diesel_emissions, 2),
        "total_emissions": round(total_emissions, 2)
    }


def allocate_product_emissions(total_emissions, product_records):
    """
    Allocate total factory emissions to products
    according to their machine-hour proportions.

    Each product record must contain:
    product_id, product_name, unit,
    production_quantity, machine_hours.
    """

    if total_emissions < 0:
        raise ValueError("Total emissions cannot be negative.")

    if not product_records:
        return []

    total_machine_hours = sum(
        record["machine_hours"]
        for record in product_records
    )

    if total_machine_hours <= 0:
        raise ValueError(
            "Total machine hours must be greater than zero."
        )

    results = []

    for record in product_records:

        machine_hours = record["machine_hours"]
        quantity = record["production_quantity"]

        if machine_hours < 0:
            raise ValueError("Machine hours cannot be negative.")

        if quantity <= 0:
            raise ValueError(
                "Production quantity must be greater than zero."
            )

        allocation_ratio = machine_hours / total_machine_hours

        allocated_emissions = total_emissions * allocation_ratio

        emissions_per_unit = allocated_emissions / quantity

        results.append({
            "product_id": record["product_id"],
            "product_name": record["product_name"],
            "unit": record["unit"],
            "production_quantity": quantity,
            "machine_hours": machine_hours,
            "allocation_ratio": round(allocation_ratio, 6),
            "allocated_emissions": round(allocated_emissions, 2),
            "emissions_per_unit": round(emissions_per_unit, 4)
        })

    return results


def simulate_reduction(
    electricity_emissions,
    diesel_emissions,
    electricity_reduction_percent=0,
    diesel_reduction_percent=0
):
    """
    Calculate hypothetical emissions after reducing
    electricity and diesel consumption.

    Does not modify database records.
    """

    values = [
        electricity_emissions,
        diesel_emissions,
        electricity_reduction_percent,
        diesel_reduction_percent
    ]

    if any(value is None for value in values):
        raise ValueError("All simulator values are required.")

    if electricity_emissions < 0 or diesel_emissions < 0:
        raise ValueError("Emissions cannot be negative.")

    if not 0 <= electricity_reduction_percent <= 100:
        raise ValueError(
            "Electricity reduction must be between 0 and 100."
        )

    if not 0 <= diesel_reduction_percent <= 100:
        raise ValueError(
            "Diesel reduction must be between 0 and 100."
        )

    projected_electricity = (
        electricity_emissions
        * (1 - electricity_reduction_percent / 100)
    )

    projected_diesel = (
        diesel_emissions
        * (1 - diesel_reduction_percent / 100)
    )

    baseline = electricity_emissions + diesel_emissions

    projected_total = projected_electricity + projected_diesel

    savings = baseline - projected_total

    reduction_percent = (
        (savings / baseline) * 100
        if baseline > 0
        else 0
    )

    return {
        "baseline_emissions": round(baseline, 2),
        "projected_electricity": round(projected_electricity, 2),
        "projected_diesel": round(projected_diesel, 2),
        "projected_emissions": round(projected_total, 2),
        "estimated_savings": round(savings, 2),
        "reduction_percent": round(reduction_percent, 2)
    }
