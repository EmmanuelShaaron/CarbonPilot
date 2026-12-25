"""Read-only SQLite access for the standalone CarbonPilot analytics dashboard."""
from __future__ import annotations
import os
import sqlite3
from pathlib import Path
from urllib.parse import quote

EXPECTED_TABLES = {"companies", "reporting_periods", "products", "product_records", "passports"}

def database_path() -> Path:
    override = os.getenv("CARBONPILOT_DB_PATH")
    if override:
        return Path(override).expanduser().resolve()
    return Path(__file__).resolve().parents[1] / "instance" / "carbonpilot.db"

def connect_read_only() -> sqlite3.Connection:
    path = database_path()
    if not path.exists():
        raise FileNotFoundError(
            f"Database not found: {path}. Set CARBONPILOT_DB_PATH to your existing CarbonPilot SQLite file."
        )
    uri = "file:" + quote(str(path), safe="/:") + "?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only = ON")
    return con

def schema_info(con: sqlite3.Connection) -> dict[str, list[str]]:
    rows = con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    result = {}
    for row in rows:
        table = row["name"]
        cols = con.execute(f'PRAGMA table_info("{table}")').fetchall()
        result[table] = [c["name"] for c in cols]
    return result

def load_tables():
    """Load known CarbonPilot tables as lists of dictionaries; absent tables become empty."""
    with connect_read_only() as con:
        schema = schema_info(con)
        data = {}
        for table in EXPECTED_TABLES:
            if table in schema:
                # Table names originate only from EXPECTED_TABLES, not user input.
                data[table] = [dict(r) for r in con.execute(f'SELECT * FROM "{table}"').fetchall()]
            else:
                data[table] = []
        return data, schema
