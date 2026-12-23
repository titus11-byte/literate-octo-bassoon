from pathlib import Path
import shutil

path = Path("app/desktop_app.py")
source = path.read_text(encoding="utf-8")

backup = Path("app/desktop_app_before_advanced_analytics.py")
shutil.copy2(path, backup)

button = '''        ttk.Button(toolbar, text="Financial Summary", command=self.show_financial_summary).pack(side="left", padx=4)'''

new_button = button + '''
        ttk.Button(toolbar, text="Advanced Analytics",
                   command=self.show_advanced_analytics).pack(side="left", padx=4)'''

if "command=self.show_advanced_analytics" not in source:
    if button not in source:
        raise SystemExit("Financial Summary button not found.")
    source = source.replace(button, new_button, 1)

method = '''
    def show_advanced_analytics(self):
        records = []

        for item in self.transactions:
            amount = float(item.get("amount") or 0)
            kind = classify(
                item.get("message"),
                item.get("transaction_type")
            )
            date_value = (
                item.get("transaction_date")
                or item.get("created_at")
            )
            day = str(date_value)[:10] if date_value else "Unknown"
            month = day[:7] if day != "Unknown" else "Unknown"

            records.append({
                "reference": item.get("transaction_code") or "N/A",
                "amount": amount,
                "type": kind,
                "day": day,
                "month": month,
                "person": (
                    item.get("recipient")
                    or item.get("phone_number")
                    or "Not identified"
                )
            })

        received_types = ("RECEIVED", "DEPOSIT")
        spent_types = (
            "SENT", "WITHDRAWAL", "PAYBILL",
            "BUY_GOODS", "AIRTIME"
        )

        received = sum(
            r["amount"] for r in records
            if r["type"] in received_types
        )
        spent = sum(
            r["amount"] for r in records
            if r["type"] in spent_types
        )

        total = sum(r["amount"] for r in records)
        average = total / len(records) if records else 0
        largest = max(records, key=lambda r: r["amount"], default=None)

        categories = {}
        daily = {}

        for record in records:
            kind = record["type"]
            categories[kind] = categories.get(kind, 0) + record["amount"]

            if record["day"] != "Unknown":
                daily[record["day"]] = daily.get(record["day"], 0) + record["amount"]

        window = tk.Toplevel(self.root)
        window.title("M-PESA Advanced Analytics")
        window.geometry("1050x760")
        window.configure(bg="#f1f5f9")

        header = tk.Frame(window, bg="#102a43", height=85)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="ADVANCED ANALYTICS DASHBOARD",
            font=("Segoe UI", 20, "bold"),
            bg="#102a43",
            fg="white"
        ).pack(pady=22)

        summary = tk.Frame(window, bg="#f1f5f9")
        summary.pack(fill="x", padx=18, pady=15)

        cards = [
            ("TOTAL VALUE", f"KES {total:,.2f}"),
            ("AVERAGE VALUE", f"KES {average:,.2f}"),
            ("LARGEST TRANSACTION",
             f"KES {largest['amount']:,.2f}" if largest else "KES 0.00"),
            ("NET CASH FLOW", f"KES {received-spent:,.2f}")
        ]

        for index, (label, value) in enumerate(cards):
            card = tk.Frame(summary, bg="white", padx=15, pady=15)
            card.grid(row=0, column=index, padx=6, sticky="nsew")
            summary.grid_columnconfigure(index, weight=1)

            tk.Label(
                card, text=label,
                font=("Segoe UI", 9, "bold"),
                bg="white", fg="#64748b"
            ).pack(anchor="w")

            tk.Label(
                card, text=value,
                font=("Segoe UI", 14, "bold"),
                bg="white", fg="#102a43"
            ).pack(anchor="w", pady=(8, 0))

        content = tk.Frame(window, bg="#f1f5f9")
        content.pack(fill="both", expand=True, padx=20, pady=8)

        category_panel = tk.LabelFrame(
            content, text="TRANSACTION CATEGORY BREAKDOWN",
            font=("Segoe UI", 11, "bold"),
            bg="white", fg="#102a43", padx=15, pady=12
        )
        category_panel.pack(fill="x", pady=8)

        if categories:
            for kind, value in sorted(categories.items()):
                row = tk.Frame(category_panel, bg="white")
                row.pack(fill="x", pady=4)

                tk.Label(
                    row, text=kind, width=18, anchor="w",
                    bg="white", fg="#334155",
                    font=("Segoe UI", 10, "bold")
                ).pack(side="left")

                tk.Label(
                    row, text=f"KES {value:,.2f}",
                    bg="white", fg="#102a43",
                    font=("Segoe UI", 10)
                ).pack(side="right")
        else:
            tk.Label(
                category_panel, text="No category data available.",
                bg="white"
            ).pack(anchor="w")

        lower = tk.Frame(content, bg="#f1f5f9")
        lower.pack(fill="both", expand=True, pady=8)

        daily_panel = tk.LabelFrame(
            lower, text="DAILY TRANSACTION ACTIVITY",
            font=("Segoe UI", 11, "bold"),
            bg="white", fg="#102a43", padx=12, pady=10
        )
        daily_panel.pack(side="left", fill="both", expand=True, padx=(0, 8))

        if daily:
            for day, value in sorted(daily.items()):
                tk.Label(
                    daily_panel,
                    text=f"{day}     KES {value:,.2f}",
                    bg="white", fg="#334155",
                    font=("Segoe UI", 10)
                ).pack(anchor="w", pady=3)
        else:
            tk.Label(
                daily_panel, text="Transaction dates not recorded.",
                bg="white"
            ).pack(anchor="w")

        top_panel = tk.LabelFrame(
            lower, text="TOP 5 TRANSACTIONS",
            font=("Segoe UI", 11, "bold"),
            bg="white", fg="#102a43", padx=12, pady=10
        )
        top_panel.pack(side="left", fill="both", expand=True, padx=(8, 0))

        top_records = sorted(
            records, key=lambda r: r["amount"], reverse=True
        )[:5]

        if top_records:
            for index, record in enumerate(top_records, start=1):
                tk.Label(
                    top_panel,
                    text=(
                        f"{index}. {record['reference']}  |  "
                        f"{record['type']}  |  "
                        f"KES {record['amount']:,.2f}"
                    ),
                    bg="white", fg="#334155",
                    font=("Segoe UI", 9)
                ).pack(anchor="w", pady=4)
        else:
            tk.Label(
                top_panel, text="No transactions available.",
                bg="white"
            ).pack(anchor="w")

        footer = tk.Label(
            window,
            text=(
                f"Transactions: {len(records)}     "
                f"Received: KES {received:,.2f}     "
                f"Spent: KES {spent:,.2f}"
            ),
            bg="#102a43", fg="white",
            font=("Segoe UI", 10, "bold"), pady=12
        )
        footer.pack(fill="x")

'''

if "def show_advanced_analytics(self):" not in source:
    marker = "    def export_csv(self):"
    if marker not in source:
        raise SystemExit("Could not find export_csv method.")
    source = source.replace(marker, method + marker, 1)

path.write_text(source, encoding="utf-8")
print("Advanced Analytics dashboard added.")
print(f"Backup created: {backup}")
