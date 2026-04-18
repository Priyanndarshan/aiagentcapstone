import os
import sqlite3

from database import DB_PATH, init_db

# fmt: off
ACCOUNTS = [
    # (account_id, account_name, avg_monthly_spend, account_age_days, country)
    ("ACC1001", "Rahul Sharma",   300.0,  1825, "IN"),   # 5-year-old, low spend
    ("ACC1002", "John Smith",    2000.0,   730, "US"),   # 2-year-old, medium spend
    ("ACC1003", "Emily Davis",   8000.0,  3650, "US"),   # 10-year-old, high spend
    ("ACC1004", "Priya Mehta",    500.0,   730, "IN"),   # 2-year-old, low spend
    ("ACC1005", "Emeka Okonkwo",   50.0,    10, "NG"),   # 10-day-old (triggers NEW_ACCOUNT)
]

TRANSACTIONS = [
    # (account_id, amount, merchant, txn_time, was_fraud)

    # ACC1001 — routine low-risk history
    ("ACC1001",   120.0, "Grocery Store",         "2024-01-15 10:30:00", 0),
    ("ACC1001",   200.0, "Pharmacy",              "2024-01-20 14:00:00", 0),
    ("ACC1001",   350.0, "Grocery Store",         "2024-02-01 09:15:00", 0),
    ("ACC1001",    75.0, "Coffee Shop",           "2024-02-14 08:45:00", 0),
    ("ACC1001",   410.0, "Restaurant",            "2024-03-05 19:30:00", 0),
    ("ACC1001", 11000.0, "forex trading platform","2023-10-15 02:30:00", 1),  # fraud

    # ACC1002 — mostly normal, two fraud entries
    ("ACC1002",  1800.0, "Electronics Store",     "2024-01-10 11:00:00", 0),
    ("ACC1002",  2200.0, "Airline",               "2024-01-22 13:00:00", 0),
    ("ACC1002",   950.0, "Hotel",                 "2024-02-03 15:30:00", 0),
    ("ACC1002", 15000.0, "crypto exchange",       "2024-02-18 02:15:00", 1),  # fraud
    ("ACC1002",   500.0, "Supermarket",           "2024-03-01 10:00:00", 0),
    ("ACC1002", 13000.0, "crypto exchange",       "2023-11-05 03:00:00", 1),  # fraud

    # ACC1003 — high-spend, two fraud entries
    ("ACC1003",  7500.0, "Jewelry Store",         "2024-01-05 12:00:00", 0),
    ("ACC1003",  9000.0, "Travel Agency",         "2024-01-25 14:30:00", 0),
    ("ACC1003",  6500.0, "Electronics Store",     "2024-02-10 11:00:00", 0),
    ("ACC1003", 25000.0, "offshore wire transfer","2024-02-20 03:00:00", 1),  # fraud
    ("ACC1003",  8200.0, "Restaurant",            "2024-03-12 20:00:00", 0),
    ("ACC1003",  9500.0, "casino online",         "2023-12-01 01:00:00", 1),  # fraud
    ("ACC1003", 55000.0, "offshore wire transfer","2023-08-10 04:00:00", 1),  # fraud

    # ACC1004 — low-risk mostly, two fraud entries
    ("ACC1004",   300.0, "Grocery Store",         "2024-01-08 09:00:00", 0),
    ("ACC1004",   150.0, "Pharmacy",              "2024-01-18 16:00:00", 0),
    ("ACC1004",   480.0, "Restaurant",            "2024-02-05 20:00:00", 0),
    ("ACC1004",  5500.0, "casino online",         "2024-02-22 01:30:00", 1),  # fraud
    ("ACC1004",   220.0, "Coffee Shop",           "2024-03-10 08:30:00", 0),
    ("ACC1004",  4000.0, "gambling site",         "2023-09-20 00:45:00", 1),  # fraud

    # ACC1005 — new account, mostly small, two fraud entries
    ("ACC1005",    30.0, "Coffee Shop",           "2024-03-08 10:00:00", 0),
    ("ACC1005",    60.0, "Pharmacy",              "2024-03-10 11:30:00", 0),
    ("ACC1005", 12000.0, "crypto exchange",       "2024-03-12 02:45:00", 1),  # fraud
    ("ACC1005",  8500.0, "gambling site",         "2024-03-14 00:30:00", 1),  # fraud
    ("ACC1005",    45.0, "Grocery Store",         "2024-03-15 09:00:00", 0),
]
# fmt: on


def seed() -> None:
    """Delete any existing DB, recreate schema, and insert demo data."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    init_db()

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executemany(
            "INSERT INTO accounts (account_id, account_name, avg_monthly_spend, "
            "account_age_days, country) VALUES (?, ?, ?, ?, ?)",
            ACCOUNTS,
        )
        conn.executemany(
            "INSERT INTO transactions (account_id, amount, merchant, txn_time, "
            "was_fraud) VALUES (?, ?, ?, ?, ?)",
            TRANSACTIONS,
        )
        conn.commit()
    finally:
        conn.close()

    fraud_count = sum(1 for t in TRANSACTIONS if t[4] == 1)
    print(
        f"Seeded {len(ACCOUNTS)} accounts and {len(TRANSACTIONS)} transactions "
        f"({fraud_count} flagged as fraud)."
    )


if __name__ == "__main__":
    seed()
