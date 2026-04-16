"""
Creates and populates the sample business SQLite database.
Run this once to set up the database.
"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "business.db")


def create_database():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # ── CUSTOMERS ──────────────────────────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            customer_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT    NOT NULL,
            region        TEXT    NOT NULL,
            segment       TEXT    NOT NULL,   -- 'Retail', 'Wholesale', 'Online'
            email         TEXT
        )
    """)

    # ── PRODUCTS ───────────────────────────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            product_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT    NOT NULL,
            category      TEXT    NOT NULL,   -- 'Electronics', 'Clothing', 'Food'
            unit_price    REAL    NOT NULL
        )
    """)

    # ── SALES ──────────────────────────────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sales (
            sale_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id   INTEGER NOT NULL,
            product_id    INTEGER NOT NULL,
            quantity      INTEGER NOT NULL,
            total_amount  REAL    NOT NULL,
            sale_date     TEXT    NOT NULL,   -- YYYY-MM-DD
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
            FOREIGN KEY (product_id)  REFERENCES products(product_id)
        )
    """)

    # ── INVENTORY ──────────────────────────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS inventory (
            inventory_id  INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id    INTEGER NOT NULL,
            stock_qty     INTEGER NOT NULL,
            warehouse     TEXT    NOT NULL,
            last_updated  TEXT    NOT NULL,
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        )
    """)

    # ── SEED DATA ──────────────────────────────────────────────────────────────
    customers = [
        ("Ravi Kumar",    "South", "Retail",    "ravi@example.com"),
        ("Priya Singh",   "North", "Wholesale", "priya@example.com"),
        ("Arjun Nair",    "South", "Online",    "arjun@example.com"),
        ("Sunita Rao",    "East",  "Retail",    "sunita@example.com"),
        ("Mohan Das",     "West",  "Online",    "mohan@example.com"),
        ("Kavya Menon",   "South", "Wholesale", "kavya@example.com"),
        ("Rahul Sharma",  "North", "Retail",    "rahul@example.com"),
        ("Anita Patel",   "West",  "Online",    "anita@example.com"),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO customers (name, region, segment, email) VALUES (?,?,?,?)",
        customers
    )

    products = [
        ("Laptop Pro 15",   "Electronics", 75000.00),
        ("Wireless Mouse",  "Electronics",  1500.00),
        ("Cotton Kurta",    "Clothing",     1200.00),
        ("Denim Jeans",     "Clothing",     2500.00),
        ("Rice (5kg)",      "Food",          400.00),
        ("Cooking Oil (1L)","Food",          180.00),
        ("Smartphone X12",  "Electronics", 45000.00),
        ("Running Shoes",   "Clothing",     3500.00),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO products (name, category, unit_price) VALUES (?,?,?)",
        products
    )

    sales = [
        # (customer_id, product_id, quantity, total_amount, sale_date)
        (1, 1, 1, 75000.00, "2025-01-05"),
        (2, 3, 5,  6000.00, "2025-01-12"),
        (3, 7, 2, 90000.00, "2025-01-20"),
        (4, 5, 10, 4000.00, "2025-01-25"),
        (1, 2, 3,  4500.00, "2025-02-03"),
        (5, 8, 2,  7000.00, "2025-02-10"),
        (6, 1, 1, 75000.00, "2025-02-14"),
        (7, 4, 4, 10000.00, "2025-02-18"),
        (8, 6, 20, 3600.00, "2025-02-22"),
        (2, 7, 3,135000.00, "2025-03-01"),
        (3, 3, 8,  9600.00, "2025-03-07"),
        (4, 2, 5,  7500.00, "2025-03-12"),
        (5, 1, 2,150000.00, "2025-03-19"),
        (6, 5, 15, 6000.00, "2025-03-25"),
        (1, 8, 1,  3500.00, "2025-04-02"),
        (7, 7, 1, 45000.00, "2025-04-08"),
        (8, 4, 3,  7500.00, "2025-04-11"),
        (2, 1, 2,150000.00, "2025-04-14"),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO sales (customer_id, product_id, quantity, total_amount, sale_date) VALUES (?,?,?,?,?)",
        sales
    )

    inventory = [
        (1, 25,  "Bangalore", "2025-04-01"),
        (2, 200, "Bangalore", "2025-04-01"),
        (3, 150, "Delhi",     "2025-04-01"),
        (4, 80,  "Delhi",     "2025-04-01"),
        (5, 500, "Chennai",   "2025-04-01"),
        (6, 300, "Chennai",   "2025-04-01"),
        (7, 40,  "Mumbai",    "2025-04-01"),
        (8, 60,  "Mumbai",    "2025-04-01"),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO inventory (product_id, stock_qty, warehouse, last_updated) VALUES (?,?,?,?)",
        inventory
    )

    conn.commit()
    conn.close()
    print(f"[✔] Database created at: {DB_PATH}")


if __name__ == "__main__":
    create_database()
