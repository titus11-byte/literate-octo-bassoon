from pathlib import Path

p = Path("app/desktop_app.py")
s = p.read_text(encoding="utf-8-sig")

# Add date filter controls
anchor = '        table_frame = tk.Frame(body, bg="white")\n'

date_ui = '''        date_filter_frame = tk.Frame(body, bg="#f3f6fb")
        date_filter_frame.pack(fill="x", pady=(0, 10))

        self.start_date_var = tk.StringVar()
        self.end_date_var = tk.StringVar()

        tk.Label(date_filter_frame, text="FROM (YYYY-MM-DD)", bg="#f3f6fb",
                 fg="#64748b", font=("Segoe UI", 8, "bold")).pack(side="left")

        tk.Entry(date_filter_frame, textvariable=self.start_date_var,
                 width=13).pack(side="left", padx=(5, 12), ipady=4)

        tk.Label(date_filter_frame, text="TO (YYYY-MM-DD)", bg="#f3f6fb",
                 fg="#64748b", font=("Segoe UI", 8, "bold")).pack(side="left")

        tk.Entry(date_filter_frame, textvariable=self.end_date_var,
                 width=13).pack(side="left", padx=5, ipady=4)

        ttk.Button(date_filter_frame, text="Apply Dates",
                   command=self.apply_date_filter).pack(side="left", padx=5)

        ttk.Button(date_filter_frame, text="Clear Dates",
                   command=self.clear_date_filter).pack(side="left", padx=5)

'''

if "self.start_date_var = tk.StringVar()" not in s:
    if anchor not in s:
        raise SystemExit("Date filter insertion point not found.")
    s = s.replace(anchor, date_ui + anchor, 1)

# Add financial summary button
chart_button = '        ttk.Button(toolbar, text="Monthly Chart", command=self.show_monthly_chart).pack(side="left", padx=4)\n'

if "command=self.show_financial_summary" not in s:
    if chart_button not in s:
        raise SystemExit("Monthly Chart button not found.")
    s = s.replace(
        chart_button,
        chart_button + '        ttk.Button(toolbar, text="Financial Summary", command=self.show_financial_summary).pack(side="left", padx=4)\n',
        1
    )

# Apply date filtering inside show_rows
search_line = '        selected_category = self.category_var.get()\n'

if "start_date = self.start_date_var.get().strip()" not in s:
    if search_line not in s:
        raise SystemExit("Search filtering section not found.")
    s = s.replace(
        search_line,
        search_line + '''        start_date = self.start_date_var.get().strip()
        end_date = self.end_date_var.get().strip()

''',
        1
    )

filter_anchor = '''            if selected_category != "ALL" and kind != selected_category:
                continue

            self.table.insert(
'''

filter_new = '''            if selected_category != "ALL" and kind != selected_category:
                continue

            date_value = item.get("transaction_date") or item.get("created_at")
            record_day = str(date_value)[:10] if date_value else ""

            if start_date and (not record_day or record_day < start_date):
                continue
            if end_date and (not record_day or record_day > end_date):
                continue

            self.table.insert(
'''

if "record_day = str(date_value)[:10]" not in s:
    if filter_anchor not in s:
        raise SystemExit("Category filter section not found.")
    s = s.replace(filter_anchor, filter_new, 1)

# Add methods
methods = '''
    def apply_date_filter(self):
        start_date = self.start_date_var.get().strip()
        end_date = self.end_date_var.get().strip()

        try:
            if start_date:
                datetime.strptime(start_date, "%Y-%m-%d")
            if end_date:
                datetime.strptime(end_date, "%Y-%m-%d")
            if start_date and end_date and start_date > end_date:
                raise ValueError("The start date cannot be after the end date.")
        except ValueError as error:
            messagebox.showerror(
                "Invalid date",
                "Use YYYY-MM-DD format and check the date range.\\n" + str(error)
            )
            return

        self.show_rows()

    def clear_date_filter(self):
        self.start_date_var.set("")
        self.end_date_var.set("")
        self.show_rows()

    def show_financial_summary(self):
        received = 0.0
        spent = 0.0
        costs = 0.0
        categories = {}

        for item in self.transactions:
            kind = classify(item.get("message"), item.get("transaction_type"))
            amount = float(item.get("amount") or 0)
            cost = float(item.get("transaction_cost") or 0)

            categories[kind] = categories.get(kind, 0) + 1
            costs += cost

            if kind in ("RECEIVED", "DEPOSIT"):
                received += amount
            elif kind in ("SENT", "WITHDRAWAL", "PAYBILL", "BUY_GOODS", "AIRTIME"):
                spent += amount

        window = tk.Toplevel(self.root)
        window.title("M-PESA Financial Summary")
        window.geometry("600x580")
        window.configure(bg="#f3f6fb")

        tk.Label(
            window, text="FINANCIAL SUMMARY",
            font=("Segoe UI", 19, "bold"),
            bg="#102a43", fg="white", pady=18
        ).pack(fill="x")

        panel = tk.Frame(window, bg="white")
        panel.pack(fill="both", expand=True, padx=20, pady=20)

        values = [
            ("Total transactions", str(len(self.transactions))),
            ("Total received", f"KES {received:,.2f}"),
            ("Total spent", f"KES {spent:,.2f}"),
            ("Net cash flow", f"KES {received - spent:,.2f}"),
            ("Transaction costs", f"KES {costs:,.2f}")
        ]

        for label, value in values:
            row = tk.Frame(panel, bg="white")
            row.pack(fill="x", padx=15, pady=10)

            tk.Label(row, text=label.upper(), bg="white", fg="#64748b",
                     font=("Segoe UI", 9, "bold")).pack(side="left")

            tk.Label(row, text=value, bg="white", fg="#102a43",
                     font=("Segoe UI", 11, "bold")).pack(side="right")

        ttk.Separator(panel).pack(fill="x", padx=15, pady=10)

        tk.Label(panel, text="TRANSACTION CATEGORY COUNTS",
                 bg="white", fg="#102a43",
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=15, pady=5)

        for kind, count in sorted(categories.items()):
            tk.Label(panel, text=f"{kind}: {count}",
                     bg="white", fg="#475569",
                     font=("Segoe UI", 10)).pack(anchor="w", padx=25, pady=2)

        tk.Label(
            window,
            text="Summary covers all imported transactions, not just filtered rows.",
            bg="#f3f6fb", fg="#64748b",
            font=("Segoe UI", 9)
        ).pack(pady=(0, 15))

'''

if "def show_financial_summary(self):" not in s:
    anchor = '    def show_transaction_details(self, event=None):\n'
    if anchor not in s:
        raise SystemExit("Transaction details method not found.")
    s = s.replace(anchor, methods + anchor, 1)

p.write_text(s, encoding="utf-8")
print("Date filters and financial summary installed.")
