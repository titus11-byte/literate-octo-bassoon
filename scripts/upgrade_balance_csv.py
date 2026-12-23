from pathlib import Path
from datetime import datetime
import re
import shutil

path = Path("app/desktop_app.py")
source = path.read_text(encoding="utf-8")

# Preserve the current version before editing.
backup = Path(
    "app/desktop_app_before_balance_csv_upgrade.py"
)
shutil.copy2(path, backup)

# Repair a literal backslash-n in the SQL query, if present.
source = source.replace(
    r"message,\n                       transaction_type",
    "message,\n                       transaction_type"
)

# Add additional calculations to the financial summary.
anchor = '        window = tk.Toplevel(self.root)\n        window.title("M-PESA Financial Summary")'

addition = '''        total_amount = sum(
            float(item.get("amount") or 0)
            for item in self.transactions
        )

        average_amount = (
            total_amount / len(self.transactions)
            if self.transactions else 0
        )

        largest_amount = max(
            (float(item.get("amount") or 0)
             for item in self.transactions),
            default=0
        )

        latest_balance = next(
            (
                item.get("account_balance")
                for item in self.transactions
                if item.get("account_balance") is not None
            ),
            None
        )

'''

if anchor not in source:
    raise SystemExit("Could not find the financial summary insertion point.")

if "average_amount = (" not in source:
    source = source.replace(anchor, addition + anchor, 1)

# Extend the financial summary values.
old_values = '''            ("Transaction costs", f"KES {costs:,.2f}")
        ]'''

new_values = '''            ("Transaction costs", f"KES {costs:,.2f}"),
            ("Total transaction value", f"KES {total_amount:,.2f}"),
            ("Average transaction", f"KES {average_amount:,.2f}"),
            ("Largest transaction", f"KES {largest_amount:,.2f}"),
            (
                "Latest recorded balance",
                f"KES {float(latest_balance):,.2f}"
                if latest_balance is not None
                else "Not recorded yet"
            )
        ]'''

if old_values not in source:
    raise SystemExit("Could not find the financial summary values list.")

source = source.replace(old_values, new_values, 1)

# Expand CSV headings and exported transaction fields.
old_header = '''                writer.writerow([
                    "Reference", "Type", "Amount KES",
                    "Sender/Recipient", "Date and Time EAT", "Original SMS"
                ])'''

new_header = '''                writer.writerow([
                    "Reference",
                    "Type",
                    "Amount KES",
                    "Transaction Cost KES",
                    "Account Balance KES",
                    "Sender/Recipient",
                    "Date and Time EAT",
                    "Original SMS"
                ])'''

if old_header not in source:
    raise SystemExit("Could not find the CSV header.")

source = source.replace(old_header, new_header, 1)

old_row = '''                    writer.writerow([
                        item["transaction_code"],
                        classify(item["message"], item.get("transaction_type")),
                        item["amount"],
                        item["recipient"] or item["phone_number"],
                        local_time(item["transaction_date"], item["created_at"]),
                        item["message"]
                    ])'''

new_row = '''                    writer.writerow([
                        item["transaction_code"],
                        classify(item["message"], item.get("transaction_type")),
                        item["amount"],
                        item.get("transaction_cost"),
                        item.get("account_balance"),
                        item["recipient"] or item["phone_number"],
                        local_time(item["transaction_date"], item["created_at"]),
                        item["message"]
                    ])'''

if old_row not in source:
    raise SystemExit("Could not find the CSV transaction row.")

source = source.replace(old_row, new_row, 1)

path.write_text(source, encoding="utf-8")
print("Financial summary and CSV export upgraded.")
print(f"Backup created: {backup}")
