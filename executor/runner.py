"""
SQL Executor Module
Executes a validated SQL query against the SQLite database
and returns results as a list of dicts (rows) plus column names.
"""

import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), "../database/business.db")


def execute_query(sql: str) -> dict:
    """
    Execute a SELECT SQL query on the business database.

    Returns a dict with keys:
        success  : bool
        columns  : list[str]
        rows     : list[tuple]
        row_count: int
        error    : str  (empty string if success)
    """
    if not os.path.exists(DB_PATH):
        return {
            "success":   False,
            "columns":   [],
            "rows":      [],
            "row_count": 0,
            "error":     f"Database not found at {DB_PATH}. Run database/create_db.py first.",
        }

    try:
        conn   = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(sql)

        columns   = [desc[0] for desc in cursor.description] if cursor.description else []
        rows      = cursor.fetchall()
        conn.close()

        return {
            "success":   True,
            "columns":   columns,
            "rows":      rows,
            "row_count": len(rows),
            "error":     "",
        }

    except sqlite3.Error as e:
        return {
            "success":   False,
            "columns":   [],
            "rows":      [],
            "row_count": 0,
            "error":     str(e),
        }


def format_table(result: dict, max_rows: int = 20) -> str:
    """
    Pretty-print the query result as a plain-text table.
    """
    if not result["success"]:
        return f"[✘] Query error: {result['error']}"

    if result["row_count"] == 0:
        return "[i] Query returned no results."

    columns = result["columns"]
    rows    = result["rows"][:max_rows]

    # Calculate column widths
    col_widths = [len(str(c)) for c in columns]
    for row in rows:
        for i, val in enumerate(row):
            col_widths[i] = max(col_widths[i], len(str(val)))

    sep = "+" + "+".join("-" * (w + 2) for w in col_widths) + "+"

    def fmt_row(values):
        return "|" + "|".join(f" {str(v):<{col_widths[i]}} " for i, v in enumerate(values)) + "|"

    lines = [
        sep,
        fmt_row(columns),
        sep,
    ]
    for row in rows:
        lines.append(fmt_row(row))
    lines.append(sep)

    if result["row_count"] > max_rows:
        lines.append(f"  ... ({result['row_count'] - max_rows} more rows not shown)")

    return "\n".join(lines)


if __name__ == "__main__":
    result = execute_query("SELECT region, SUM(total_amount) as total FROM sales JOIN customers ON sales.customer_id = customers.customer_id GROUP BY region;")
    print(format_table(result))
