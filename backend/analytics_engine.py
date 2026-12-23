import sqlite3
from pathlib import Path
from collections import defaultdict
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "database" / "mpesa.db"

CATEGORIES = [
    "RECEIVED", "SENT", "WITHDRAWAL", "DEPOSIT",
    "PAYBILL", "BUY_GOODS", "AIRTIME", "UNCLASSIFIED"
]

INCOMING = {"RECEIVED", "DEPOSIT"}
OUTGOING = {"SENT", "WITHDRAWAL", "PAYBILL", "BUY_GOODS", "AIRTIME"}


def parse_date(value):
    if not value:
        return None

    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def run_analytics():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    try:
        rows = conn.execute("""
            SELECT transaction_code, amount, transaction_date,
                   created_at, transaction_type, transaction_cost,
                   account_balance
            FROM transactions
            ORDER BY id
        """).fetchall()

        totals = {category: 0.0 for category in CATEGORIES}
        counts = {category: 0 for category in CATEGORIES}

        daily = defaultdict(lambda: {
            "received": 0.0, "spent": 0.0, "count": 0
        })

        monthly = defaultdict(lambda: {
            "received": 0.0, "spent": 0.0, "count": 0
        })

        transaction_costs = 0.0
        total_value = 0.0
        automatic_dates = 0
        undated = 0
        latest_balance = None
        latest_balance_date = None

        for row in rows:
            amount = float(row["amount"] or 0)
            cost = float(row["transaction_cost"] or 0)

            category = (row["transaction_type"] or "UNCLASSIFIED").upper()

            if category not in totals:
                category = "UNCLASSIFIED"

            totals[category] += amount
            counts[category] += 1

            transaction_costs += cost
            total_value += amount

            if row["account_balance"] is not None:
                latest_balance = float(row["account_balance"])
                latest_balance_date = row["created_at"]

            date = parse_date(row["transaction_date"])

            if date is None:
                date = parse_date(row["created_at"])
                if date is not None:
                    automatic_dates += 1

            if date is None:
                undated += 1
                continue

            day = date.strftime("%Y-%m-%d")
            month = date.strftime("%Y-%m")

            daily[day]["count"] += 1
            monthly[month]["count"] += 1

            if category in INCOMING:
                daily[day]["received"] += amount
                monthly[month]["received"] += amount

            elif category in OUTGOING:
                daily[day]["spent"] += amount
                monthly[month]["spent"] += amount

        received = sum(totals[c] for c in INCOMING)
        spent = sum(totals[c] for c in OUTGOING)

        print("\n========================================")
        print("          M-PESA ANALYTICS PRO")
        print("========================================")

        print("\nGENERAL OVERVIEW")
        print("----------------------------------------")
        print("Total transactions:", len(rows))
        print("Total transaction value: KES {:,.2f}".format(total_value))
        print("Money received: KES {:,.2f}".format(received))
        print("Money spent: KES {:,.2f}".format(spent))
        print("NET CASH FLOW: KES {:,.2f}".format(received - spent))

        print("\nTRANSACTION BREAKDOWN")
        print("----------------------------------------")

        for category in CATEGORIES:
            print(
                "{:<15} KES {:>12,.2f} | Count: {}".format(
                    category, totals[category], counts[category]
                )
            )

        print("\nTRANSACTION COSTS")
        print("----------------------------------------")
        print("Total transaction costs: KES {:,.2f}".format(transaction_costs))

        print("\nACCOUNT BALANCE")
        print("----------------------------------------")

        if latest_balance is not None:
            print("Latest recorded balance: KES {:,.2f}".format(latest_balance))
            print("Recorded at:", latest_balance_date)
        else:
            print("No account balance recorded yet.")

        print("\nDATE INFORMATION")
        print("----------------------------------------")
        print("Using automatic entry timestamps:", automatic_dates)
        print("Transactions without dates:", undated)

        print("\nDAILY SUMMARY")
        print("----------------------------------------")

        if not daily:
            print("No dated transactions available.")

        for day, item in sorted(daily.items()):
            print(
                day,
                "| Received: KES {:,.2f}".format(item["received"]),
                "| Spent: KES {:,.2f}".format(item["spent"]),
                "| Transactions:", item["count"]
            )

        print("\nMONTHLY SUMMARY")
        print("----------------------------------------")

        if not monthly:
            print("No monthly records available.")

        for month, item in sorted(monthly.items()):
            print(
                month,
                "| Received: KES {:,.2f}".format(item["received"]),
                "| Spent: KES {:,.2f}".format(item["spent"]),
                "| Transactions:", item["count"]
            )

        print("\n========================================")
        print("Analytics completed successfully.")
        print("========================================")

    except sqlite3.Error as error:
        print("Database error:", error)

    finally:
        conn.close()


if __name__ == "__main__":
    run_analytics()
