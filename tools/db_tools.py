"""SQLite tools. Identifiers are validated and values are always bound parameters."""
import json
import os
import re
import sqlite3
from contextlib import closing

from crewai.tools import tool

from config import DB_PATH

TYPES = r"(INTEGER|TEXT|REAL|BLOB|NUMERIC)"
CONSTRAINTS = r"(\s+(PRIMARY KEY|AUTOINCREMENT|NOT NULL|UNIQUE))*"


def _ident(name: str) -> str:
    if not re.fullmatch(r"[A-Za-z_]\w*", name) or name.lower().startswith("sqlite_"):
        raise ValueError(f"invalid identifier: {name!r}")
    return f'"{name}"'


def _execute(sql, params=(), many=False):
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB_PATH)) as conn, conn:  # commit or rollback, then close
        cur = conn.executemany(sql, params) if many else conn.execute(sql, params)
        columns = [d[0] for d in cur.description or []]
        rows = [dict(zip(columns, r)) for r in cur.fetchmany(100)] if columns else []
        return rows, cur.rowcount


def _where(where_json: str):
    where = json.loads(where_json or "{}")
    clause = " AND ".join(f"{_ident(k)} IS ?" for k in where)
    return (f" WHERE {clause}" if clause else ""), list(where.values())


@tool("describe_database")
def describe_database() -> str:
    """List all tables with their CREATE statements."""
    rows, _ = _execute("SELECT name, sql FROM sqlite_master WHERE type='table' "
                       "AND name NOT LIKE 'sqlite_%'")
    return json.dumps(rows)


@tool("create_table")
def create_table(table: str, columns_json: str) -> str:
    """Create a table. columns_json maps column name to definition, e.g.
    {"id": "INTEGER PRIMARY KEY AUTOINCREMENT", "name": "TEXT NOT NULL"}"""
    try:
        columns = json.loads(columns_json)
        parts = []
        for name, spec in columns.items():
            if not re.fullmatch(TYPES + CONSTRAINTS, spec.strip(), re.I):
                return f"ERROR: unsupported column definition: {spec}"
            parts.append(f"{_ident(name)} {spec}")
        _execute(f"CREATE TABLE IF NOT EXISTS {_ident(table)} ({', '.join(parts)})")
        return f"Table {table} is ready (an existing table is left unchanged)"
    except Exception as exc:
        return f"ERROR: {exc}"


@tool("insert_rows")
def insert_rows(table: str, rows_json: str) -> str:
    """Insert rows. rows_json is a JSON array of objects that share the same keys."""
    try:
        rows = json.loads(rows_json)
        keys = list(rows[0])
        if any(set(r) != set(keys) for r in rows):
            return "ERROR: all rows must have the same keys"
        sql = (f"INSERT INTO {_ident(table)} ({', '.join(map(_ident, keys))}) "
               f"VALUES ({', '.join('?' * len(keys))})")
        _, count = _execute(sql, [[r[k] for k in keys] for r in rows], many=True)
        return f"Inserted {count} row(s)"
    except Exception as exc:
        return f"ERROR: {exc}"


@tool("update_rows")
def update_rows(table: str, values_json: str, where_json: str) -> str:
    """Update rows. values_json: {"column": new_value}. where_json: {"column": value}
    equality filters joined with AND. where_json is required."""
    try:
        values = json.loads(values_json)
        clause, where_params = _where(where_json)
        if not values or not clause:
            return "ERROR: both values and a non-empty where filter are required"
        assignments = ", ".join(f"{_ident(k)} = ?" for k in values)
        _, count = _execute(f"UPDATE {_ident(table)} SET {assignments}{clause}",
                            list(values.values()) + where_params)
        return f"Updated {count} row(s)"
    except Exception as exc:
        return f"ERROR: {exc}"


@tool("select_rows")
def select_rows(table: str, where_json: str = "{}") -> str:
    """Read up to 100 rows, optionally filtered by {"column": value}."""
    try:
        clause, params = _where(where_json)
        rows, _ = _execute(f"SELECT * FROM {_ident(table)}{clause}", params)
        return json.dumps(rows, default=str)
    except Exception as exc:
        return f"ERROR: {exc}"


@tool("truncate_table")
def truncate_table(table: str) -> str:
    """Delete ALL rows from a table. The user is asked to confirm in the terminal."""
    try:
        name = _ident(table)
        if os.getenv("AUTO_APPROVE", "").lower() != "true":
            try:
                answer = input(f"\nDelete ALL rows from '{table}'? Type yes to confirm: ")
            except EOFError:
                answer = ""
            if answer.strip().lower() != "yes":
                return "Cancelled by the user. Do not retry."
        _, count = _execute(f"DELETE FROM {name}")
        return f"Truncated {table}: removed {count} row(s)"
    except Exception as exc:
        return f"ERROR: {exc}"


# database state changes between calls, so never cache
DB_TOOLS = [describe_database, create_table, insert_rows, update_rows, select_rows, truncate_table]
for _t in DB_TOOLS:
    _t.cache_function = lambda *args, **kwargs: False
