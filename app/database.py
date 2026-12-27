
import sqlite3
from pathlib import Path
import json
import re

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "demo.db"

def initialize_database():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS customers (
                customer_id INTEGER PRIMARY KEY,
                customer_name TEXT NOT NULL,
                region TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id INTEGER PRIMARY KEY,
                customer_id INTEGER,
                product TEXT NOT NULL,
                amount REAL NOT NULL,
                order_date TEXT NOT NULL,
                FOREIGN KEY(customer_id)
                    REFERENCES customers(customer_id)
            )
        """)

        customer_count = connection.execute(
            "SELECT COUNT(*) FROM customers"
        ).fetchone()[0]

        if customer_count == 0:
            customers = [
                (1, "Rahul", "North"),
                (2, "Priya", "South"),
                (3, "Amit", "East"),
                (4, "Neha", "West"),
                (5, "Rohit", "North"),
            ]

            connection.executemany(
                "INSERT INTO customers VALUES (?, ?, ?)",
                customers
            )

        order_count = connection.execute(
            "SELECT COUNT(*) FROM orders"
        ).fetchone()[0]

        if order_count == 0:
            orders = [
                (101, 1, "Laptop", 65000, "2026-01-10"),
                (102, 2, "Mobile", 25000, "2026-01-12"),
                (103, 3, "Tablet", 30000, "2026-01-15"),
                (104, 4, "Laptop", 70000, "2026-02-02"),
                (105, 5, "Mobile", 22000, "2026-02-05"),
                (106, 1, "Monitor", 15000, "2026-02-10"),
                (107, 2, "Laptop", 62000, "2026-02-12"),
                (108, 3, "Mobile", 27000, "2026-03-01"),
                (109, 4, "Tablet", 35000, "2026-03-04"),
                (110, 5, "Monitor", 18000, "2026-03-08"),
            ]

            connection.executemany(
                "INSERT INTO orders VALUES (?, ?, ?, ?, ?)",
                orders
            )

        connection.commit()

def get_database_schema():
    return """
    TABLE: customers
    - customer_id: INTEGER
    - customer_name: TEXT
    - region: TEXT

    TABLE: orders
    - order_id: INTEGER
    - customer_id: INTEGER
    - product: TEXT
    - amount: REAL
    - order_date: TEXT

    RELATIONSHIP:
    orders.customer_id = customers.customer_id
    """

def run_readonly_sql(sql: str) -> str:
    """
    Execute a read-only SQL SELECT query against the sample database.
    """

    sql = sql.strip()

    if not sql:
        return json.dumps({"error": "Empty SQL query"})

    if not re.match(r"^(SELECT|WITH)\b", sql, re.IGNORECASE):
        return json.dumps({
            "error": "Only SELECT queries are permitted"
        })

    connection = None

    try:
        connection = sqlite3.connect(
            f"file:{DB_PATH.as_posix()}?mode=ro",
            uri=True
        )

        connection.row_factory = sqlite3.Row

        allowed_actions = {
            sqlite3.SQLITE_SELECT,
            sqlite3.SQLITE_READ,
            sqlite3.SQLITE_FUNCTION,
        }

        if hasattr(sqlite3, "SQLITE_RECURSIVE"):
            allowed_actions.add(sqlite3.SQLITE_RECURSIVE)

        def authorize(action, arg1, arg2, database, trigger):
            if action in allowed_actions:
                return sqlite3.SQLITE_OK

            return sqlite3.SQLITE_DENY

        connection.set_authorizer(authorize)

        cursor = connection.execute(sql)

        columns = [
            column[0] for column in cursor.description
        ]

        rows = cursor.fetchmany(101)

        truncated = len(rows) > 100
        rows = rows[:100]

        result = {
            "columns": columns,
            "rows": [dict(row) for row in rows],
            "row_count": len(rows),
            "truncated": truncated
        }

        print("\n========== AGENT SQL TRACE ==========")
        print("Generated SQL:", sql)
        print("Columns:", columns)
        print("Database results:", result)
        print("====================================\n")

        return json.dumps(result)

    except sqlite3.Error as error:
        return json.dumps({
            "error": f"SQL execution failed: {error}"
        })

    finally:
        if connection:
            connection.close()