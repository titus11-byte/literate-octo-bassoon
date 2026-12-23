import sqlite3
import csv
import argparse
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "database" / "mpesa.db"
EXPORT_DIR = BASE_DIR / "exports"

def export_csv():
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    output_file = EXPORT_DIR / "mpesa_transactions.csv"

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    try:
        cursor = conn.execute("""
            SELECT
                transaction_code,
                amount,
                phone_number,
                recipient,
                transaction_date,
                message,
                created_at
            FROM transactions
            ORDER BY id DESC
        """)

        rows = cursor.fetchall()

        with open(output_file, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)

            writer.writerow([
                "Transaction Code",
                "Amount (KES)",
                "Phone Number",
                "Recipient",
                "Transaction Date",
                "Original SMS",
                "Archived At"
            ])

            for row in rows:
                writer.writerow(list(row))

        print(f"Export successful!")
        print(f"Transactions exported: {len(rows)}")
        print(f"File: {output_file}")

    except sqlite3.Error as error:
        print(f"Database error: {error}")

    finally:
        conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["export"])
    args = parser.parse_args()

    if args.action == "export":
        export_csv()
