from pathlib import Path

p = Path("app/desktop_app.py")
s = p.read_text(encoding="utf-8-sig")

binding = '        self.table.pack(side="left", fill="both", expand=True)\n'

if 'def show_transaction_details(self, event=None):' in s:
    raise SystemExit("Transaction details already installed.")

if binding not in s:
    raise SystemExit("Table insertion point not found.")

s = s.replace(
    binding,
    binding + '        self.table.bind("<<TreeviewSelect>>", self.show_transaction_details)\n',
    1
)

method = '''
    def show_transaction_details(self, event=None):
        selected = self.table.selection()

        if not selected:
            return

        values = self.table.item(selected[0], "values")

        if not values:
            return

        reference = values[0]

        item = next(
            (record for record in self.transactions
             if (record.get("transaction_code") or "N/A") == reference),
            None
        )

        if item is None:
            return

        kind = classify(item.get("message"), item.get("transaction_type"))
        amount = float(item.get("amount") or 0)
        cost = item.get("transaction_cost")
        balance = item.get("account_balance")
        person = item.get("recipient") or item.get("phone_number") or "Not identified"
        date = local_time(item.get("transaction_date"), item.get("created_at"))

        window = tk.Toplevel(self.root)
        window.title("Transaction Details")
        window.geometry("650x650")
        window.minsize(500, 500)
        window.configure(bg="#f3f6fb")

        tk.Label(
            window,
            text="TRANSACTION DETAILS",
            font=("Segoe UI", 19, "bold"),
            bg="#102a43",
            fg="white",
            pady=18
        ).pack(fill="x")

        details = tk.Frame(window, bg="white")
        details.pack(fill="x", padx=20, pady=20)

        fields = [
            ("REFERENCE", reference),
            ("CATEGORY", kind),
            ("AMOUNT", f"KES {amount:,.2f}"),
            ("SENDER / RECIPIENT", person),
            ("DATE & TIME (EAT)", date),
            ("TRANSACTION COST", f"KES {float(cost):,.2f}" if cost is not None else "Not recorded"),
            ("ACCOUNT BALANCE", f"KES {float(balance):,.2f}" if balance is not None else "Not recorded")
        ]

        for label, value in fields:
            row = tk.Frame(details, bg="white")
            row.pack(fill="x", padx=15, pady=9)

            tk.Label(
                row, text=label,
                font=("Segoe UI", 9, "bold"),
                fg="#64748b", bg="white",
                width=23, anchor="w"
            ).pack(side="left")

            tk.Label(
                row, text=str(value),
                font=("Segoe UI", 10, "bold"),
                fg="#172033", bg="white",
                wraplength=350, justify="left"
            ).pack(side="left", fill="x", expand=True)

        tk.Label(
            window,
            text="ORIGINAL M-PESA MESSAGE",
            font=("Segoe UI", 10, "bold"),
            bg="#f3f6fb",
            fg="#102a43"
        ).pack(anchor="w", padx=22, pady=(5, 5))

        message_box = tk.Text(
            window,
            height=7,
            wrap="word",
            font=("Segoe UI", 10),
            bg="white",
            fg="#172033",
            relief="solid",
            bd=1
        )
        message_box.pack(fill="both", expand=True, padx=20, pady=(0, 15))
        message_box.insert("1.0", item.get("message") or "No original message available.")
        message_box.config(state="disabled")

        ttk.Button(
            window,
            text="Close",
            command=window.destroy
        ).pack(pady=(0, 15))

'''

anchor = '    def export_csv(self):\n'

if anchor not in s:
    raise SystemExit("Export function not found.")

s = s.replace(anchor, method + anchor, 1)

p.write_text(s, encoding="utf-8")
print("Transaction details panel installed successfully.")
