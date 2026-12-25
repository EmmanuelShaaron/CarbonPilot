"""Read-only access to the existing CarbonPilot SQLite database."""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from urllib.parse import quote

import pandas as pd


def get_database_path() -> Path:
    """Use CARBONPILOT_DB_PATH when set; otherwise use the project's instance DB."""
    override = os.environ.get("CARBONPILOT_DB_PATH")
    if override:
        return Path(override).expanduser().resolve()
    # analytics_dashboard/database_reader.py -> project root / instance / carbonpilot.db
    return Path(__file__).resolve().parents[1] / "instance" / "carbonpilot.db"


def get_read_only_connection() -> sqlite3.Connection:
    path = get_database_path()
    if not path.is_file():
        raise FileNotFoundError(
            f"CarbonPilot database not found: {path}\n"
            "Set CARBONPILOT_DB_PATH to the location of your existing carbonpilot.db."
        )

    # SQLite URI mode=ro prevents opening the database for writes.
    uri = f"file:{quote(str(path.resolve()), safe='/')}?mode=ro"
    connection = sqlite3.connect(uri, uri=True, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    return connection


def get_table_names(connection: sqlite3.Connection) -> list[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [row["name"] for row in rows]


def load_dashboard_data():
    """
    Load saved CarbonPilot activity and product records.

    Expected inspected schema:
      companies(id, company_name, industry, city, state)
      reporting_periods(id, company_id, report_month, report_year,
        electricity_kwh, diesel_litres, electricity_factor, diesel_factor, ...)
      products(id, company_id, product_name, unit)
      product_records(id, reporting_period_id, product_id,
        production_quantity, machine_hours)
    """
    with get_read_only_connection() as connection:
        tables = set(get_table_names(connection))
        required = {"companies", "reporting_periods", "products", "product_records"}
        missing = required - tables
        if missing:
            raise RuntimeError(
                "The database does not match the inspected CarbonPilot schema. "
                f"Missing tables: {', '.join(sorted(missing))}"
            )

        periods = pd.read_sql_query(
            """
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
            FROM reporting_periods AS rp
            JOIN companies AS c ON c.id = rp.company_id
            ORDER BY rp.report_year, rp.report_month
            """,
            connection,
        )

        products = pd.read_sql_query(
            """
            SELECT
                p.id AS product_id,
                p.company_id,
                p.product_name,
                p.unit,
                pr.id AS product_record_id,
                pr.reporting_period_id,
                rp.report_month,
                rp.report_year,
                pr.production_quantity,
                pr.machine_hours,
                (rp.electricity_kwh * rp.electricity_factor
                    + rp.diesel_litres * rp.diesel_factor)
                    AS period_emissions_kg
            FROM products AS p
            LEFT JOIN product_records AS pr ON pr.product_id = p.id
            LEFT JOIN reporting_periods AS rp
                ON rp.id = pr.reporting_period_id
                AND rp.company_id = p.company_id
            ORDER BY rp.report_year, rp.report_month, p.product_name
            """,
            connection,
        )

        companies = pd.read_sql_query(
            """
            SELECT id AS company_id, company_name, industry, city, state
            FROM companies
            ORDER BY company_name
            """,
            connection,
        )

        return periods, products, companies, sorted(tables)
