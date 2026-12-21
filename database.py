
import sqlite3
from config import Config


def get_db_connection():
    """Create and return a database connection."""

    Config.DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(Config.DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def init_db():
    """Create all CarbonPilot database tables."""

    connection = get_db_connection()

    connection.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS companies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            company_name TEXT NOT NULL,
            industry TEXT NOT NULL,
            city TEXT NOT NULL,
            state TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (user_id)
                REFERENCES users(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            unit TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            UNIQUE(company_id, product_name),

            FOREIGN KEY (company_id)
                REFERENCES companies(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS reporting_periods (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL,
            report_month INTEGER NOT NULL
                CHECK(report_month BETWEEN 1 AND 12),
            report_year INTEGER NOT NULL,
            electricity_kwh REAL NOT NULL
                CHECK(electricity_kwh >= 0),
            diesel_litres REAL NOT NULL
                CHECK(diesel_litres >= 0),

            electricity_factor REAL NOT NULL,
            diesel_factor REAL NOT NULL,
            methodology_note TEXT,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            UNIQUE(company_id, report_month, report_year),

            FOREIGN KEY (company_id)
                REFERENCES companies(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS product_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reporting_period_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            production_quantity REAL NOT NULL
                CHECK(production_quantity > 0),
            machine_hours REAL NOT NULL
                CHECK(machine_hours >= 0),

            UNIQUE(reporting_period_id, product_id),

            FOREIGN KEY (reporting_period_id)
                REFERENCES reporting_periods(id)
                ON DELETE CASCADE,

            FOREIGN KEY (product_id)
                REFERENCES products(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS passports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reporting_period_id INTEGER NOT NULL UNIQUE,
            public_token TEXT NOT NULL UNIQUE,
            selected_fields TEXT NOT NULL,
            is_published INTEGER NOT NULL DEFAULT 0
                CHECK(is_published IN (0, 1)),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (reporting_period_id)
                REFERENCES reporting_periods(id)
                ON DELETE CASCADE
        );
    """)

    connection.commit()
    connection.close()
