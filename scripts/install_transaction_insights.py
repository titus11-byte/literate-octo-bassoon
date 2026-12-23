from pathlib import Path
from datetime import datetime
import shutil
import py_compile
import sys

app = Path("app/desktop_app.py")
source = app.read_text(encoding="utf-8")

button_marker = 'text="Transaction Insights"'
method_marker = "    def show_transaction_insights(self):"

if button_marker in source or method_marker in source:
    raise SystemExit("Transaction Insights appears to be installed already. No changes made.")

old_button = '''        ttk.Button(toolbar, text="Financial Charts",
                   command=self.show_financial_charts).pack(side="left", padx=4)
'''

if old_button not in source:
    raise SystemExit("Could not locate the Financial Charts button. No changes made.")

method_anchor = "    def show_financial_charts(self):"
if source.count(method_anchor) != 1:
    raise SystemExit("Could not uniquely locate show_financial_charts. No changes made.")

backup = app.with_name(
    f"desktop_app_before_insights_install_{datetime.now().strftime('%Y%m%d_%H%M%S')}.py"
)
shutil.copy2(app, backup)

button = old_button + '''        ttk.Button(toolbar, text="Transaction Insights",
                   command=self.show_transaction_insights).pack(side="left", padx=4)
'''

method = r'''
    def show_transaction_insights(self):
        from collections import defaultdict

        received_types = {"RECEIVED", "DEPOSIT"}
        spent_types = {"SENT", "WITHDRAWAL", "PAYBILL", "BUY_GOODS", "AIRTIME"}
        recipient_types = {"SENT", "PAYBILL", "BUY_GOODS", "AIRTIME"}

        daily = defaultdict(lambda: {"received": 0.0, "spent": 0.0})
        weekly = defaultdict(lambda: {"received": 0.0, "spent": 0.0})
        monthly = defaultdict(lambda: {"received": 0.0, "spent": 0.0})
        recipients = defaultdict(lambda: {"count": 0, "total": 0.0})
        categories = defaultdict(lambda: {"count": 0, "total": 0.0})

        total_received = 0.0
        total_spent = 0.0
        missing_dates = 0
        missing_people = 0
        valid_dates = 0

        for item in self.transactions:
            try:
                amount = float(item.get("amount") or 0)
            except (ValueError, TypeError):
                amount = 0.0

            kind = classify(item.get("message"), item.get("transaction_type"))
            categories[kind]["count"] += 1
            categories[kind]["total"] += amount

            if kind in received_types:
                total_received += amount
            elif kind in spent_types:
                total_spent += amount

            raw_date = item.get("transaction_date")
            parsed_date = None

            if raw_date:
                try:
                    parsed_date = datetime.fromisoformat(
                        str(raw_date).replace("Z", "+00:00")
                    ).date()
                except (ValueError, TypeError):
                    parsed_date = None

            if parsed_date:
                valid_dates += 1
                day_key = parsed_date.isoformat()
                iso = parsed_date.isocalendar()
                week_key = f"{iso.year}-W{iso.week:02d}"
                month_key = parsed_date.strftime("%Y-%m")

                if kind in received_types:
                    daily[day_key]["received"] += amount
                    weekly[week_key]["received"] += amount
                    monthly[month_key]["received"] += amount
                elif kind in spent_types:
                    daily[day_key]["spent"] += amount
                    weekly[week_key]["spent"] += amount
                    monthly[month_key]["spent"] += amount
            else:
                missing_dates += 1

            person = (
                item.get("recipient")
                or item.get("phone_number")
            )
            if not person:
                missing_people += 1

            if person and kind in recipient_types:
                recipients[str(person)]["count"] += 1
                recipients[str(person)]["total"] += amount

        window = tk.Toplevel(self.root)
        window.title("M-PESA Transaction Insights")
        window.geometry("1100x760")
        window.minsize(850, 600)
        window.configure(bg="#f1f5f9")

        header = tk.Frame(window, bg="#102a43", padx=20, pady=16)
        header.pack(fill="x")

        tk.Label(
            header,
            text="TRANSACTION INSIGHTS",
            font=("Segoe UI", 19, "bold"),
            bg="#102a43",
            fg="white"
        ).pack(anchor="w")

        tk.Label(
            header,
            text="Cash flow, recipient activity, categories and data quality",
            font=("Segoe UI", 10),
            bg="#102a43",
            fg="#d9e2ec"
        ).pack(anchor="w", pady=(4, 0))

        summary = tk.Frame(window, bg="#f1f5f9", padx=12, pady=12)
        summary.pack(fill="x")

        net = total_received - total_spent
        summary_items = [
            ("TRANSACTIONS", str(len(self.transactions))),
            ("MONEY RECEIVED", f"KES {total_received:,.2f}"),
            ("MONEY SPENT", f"KES {total_spent:,.2f}"),
            ("NET CASH FLOW", f"KES {net:,.2f}")
        ]

        for title, value in summary_items:
            card = tk.Frame(summary, bg="white", padx=12, pady=10)
            card.pack(side="left", fill="both", expand=True, padx=4)
            tk.Label(
                card, text=title, bg="white", fg="#627d98",
                font=("Segoe UI", 8, "bold")
            ).pack(anchor="w")
            tk.Label(
                card, text=value, bg="white", fg="#102a43",
                font=("Segoe UI", 12, "bold")
            ).pack(anchor="w", pady=(5, 0))

        notebook = ttk.Notebook(window)
        notebook.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        cash_tab = tk.Frame(notebook, bg="white", padx=12, pady=12)
        recipient_tab = tk.Frame(notebook, bg="white", padx=12, pady=12)
        category_tab = tk.Frame(notebook, bg="white", padx=12, pady=12)

        notebook.add(cash_tab, text="Cash Flow")
        notebook.add(recipient_tab, text="Top Recipients")
        notebook.add(category_tab, text="Categories & Data Quality")

        def add_tree(parent, columns, headings, height=12):
            tree = ttk.Treeview(
                parent,
                columns=columns,
                show="headings",
                height=height
            )
            for column, heading in zip(columns, headings):
                tree.heading(column, text=heading)
                tree.column(column, width=150, anchor="center")
            tree.pack(fill="both", expand=True, pady=(8, 0))
            return tree

        tk.Label(
            cash_tab,
            text="Daily, weekly and monthly cash flow",
            bg="white", fg="#102a43",
            font=("Segoe UI", 12, "bold")
        ).pack(anchor="w")

        cash_tree = add_tree(
            cash_tab,
            ("period_type", "period", "received", "spent", "net"),
            ("PERIOD TYPE", "PERIOD", "RECEIVED (KES)", "SPENT (KES)", "NET (KES)")
        )

        for label, dataset in (
            ("DAILY", daily),
            ("WEEKLY", weekly),
            ("MONTHLY", monthly)
        ):
            for period in sorted(dataset.keys(), reverse=True):
                values = dataset[period]
                incoming = values["received"]
                outgoing = values["spent"]
                cash_tree.insert(
                    "", "end",
                    values=(
                        label,
                        period,
                        f"{incoming:,.2f}",
                        f"{outgoing:,.2f}",
                        f"{incoming - outgoing:,.2f}"
                    )
                )

        if valid_dates == 0:
            tk.Label(
                cash_tab,
                text="No valid transaction dates are available. Add genuine transaction dates to enable dated cash-flow reports. Import timestamps are intentionally excluded.",
                bg="white", fg="#9b2c2c",
                font=("Segoe UI", 9),
                wraplength=900,
                justify="left"
            ).pack(anchor="w", pady=10)

        tk.Label(
            recipient_tab,
            text="Top 10 identified recipients by outgoing transaction value",
            bg="white", fg="#102a43",
            font=("Segoe UI", 12, "bold")
        ).pack(anchor="w")

        recipient_tree = add_tree(
            recipient_tab,
            ("person", "count", "total"),
            ("RECIPIENT / PHONE", "TRANSACTIONS", "TOTAL SENT (KES)")
        )

        ranked = sorted(
            recipients.items(),
            key=lambda entry: entry[1]["total"],
            reverse=True
        )[:10]

        for person, details in ranked:
            recipient_tree.insert(
                "", "end",
                values=(
                    person,
                    details["count"],
                    f'{details["total"]:,.2f}'
                )
            )

        if not ranked:
            tk.Label(
                recipient_tab,
                text="No identified outgoing recipients are available yet.",
                bg="white", fg="#627d98"
            ).pack(anchor="w", pady=10)

        tk.Label(
            category_tab,
            text="Transaction category frequency and value",
            bg="white", fg="#102a43",
            font=("Segoe UI", 12, "bold")
        ).pack(anchor="w")

        category_tree = add_tree(
            category_tab,
            ("category", "count", "total"),
            ("CATEGORY", "TRANSACTION COUNT", "TOTAL VALUE (KES)")
        )

        for category, details in sorted(
            categories.items(),
            key=lambda entry: entry[1]["count"],
            reverse=True
        ):
            category_tree.insert(
                "", "end",
                values=(
                    category,
                    details["count"],
                    f'{details["total"]:,.2f}'
                )
            )

        quality = tk.LabelFrame(
            category_tab,
            text="Data Quality",
            bg="white",
            fg="#102a43",
            padx=12,
            pady=10
        )
        quality.pack(fill="x", pady=(12, 0))

        quality_items = [
            f"Records with genuine transaction dates: {valid_dates}",
            f"Records missing or having invalid transaction dates: {missing_dates}",
            f"Records missing both recipient and phone number: {missing_people}",
            f"Records with recipient details: {len(self.transactions) - missing_people}"
        ]

        for item in quality_items:
            tk.Label(
                quality,
                text=item,
                bg="white",
                fg="#334e68",
                font=("Segoe UI", 9)
            ).pack(anchor="w", pady=2)

        tk.Label(
            quality,
            text="Note: created_at is not used for historical cash-flow periods.",
            bg="white",
            fg="#627d98",
            font=("Segoe UI", 9, "italic")
        ).pack(anchor="w", pady=(6, 0))

'''

updated = source.replace(old_button, button, 1)
updated = updated.replace(method_anchor, method + "\n" + method_anchor, 1)

try:
    app.write_text(updated, encoding="utf-8")
    py_compile.compile(str(app), doraise=True)
except Exception as error:
    shutil.copy2(backup, app)
    print("Installation failed. Original application restored.")
    print(error)
    sys.exit(1)

print("Transaction Insights installed successfully.")
print(f"Safety backup: {backup}")
print("Python syntax check: PASSED")
