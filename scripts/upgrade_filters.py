from pathlib import Path

p = Path("app/desktop_app.py")
s = p.read_text(encoding="utf-8-sig")

old = '''        search.bind("<KeyRelease>", lambda event: self.show_rows())

        ttk.Button(toolbar, text="Refresh", command=self.refresh).pack(side="left", padx=4)
'''

new = '''        search.bind("<KeyRelease>", lambda event: self.show_rows())

        self.category_var = tk.StringVar(value="ALL")
        self.category_filter = ttk.Combobox(
            toolbar,
            textvariable=self.category_var,
            values=[
                "ALL", "RECEIVED", "SENT", "WITHDRAWAL",
                "DEPOSIT", "PAYBILL", "BUY_GOODS",
                "AIRTIME", "UNCLASSIFIED"
            ],
            state="readonly",
            width=16
        )
        self.category_filter.pack(side="left", padx=5)
        self.category_filter.bind(
            "<<ComboboxSelected>>",
            lambda event: self.show_rows()
        )

        ttk.Button(toolbar, text="Refresh", command=self.refresh).pack(side="left", padx=4)
'''

if old not in s:
    raise SystemExit("Could not locate toolbar insertion point. No changes made.")

s = s.replace(old, new, 1)

old = '''            kind = classify(message)
            reference = item["transaction_code"] or "N/A"
'''

new = '''            kind = classify(message, item.get("transaction_type"))
            reference = item["transaction_code"] or "N/A"
'''

if old not in s:
    raise SystemExit("Could not locate transaction classification line. No changes made.")

s = s.replace(old, new, 1)

old = '''        query = self.search_var.get().strip().lower()

        for item in self.transactions:
'''

new = '''        query = self.search_var.get().strip().lower()
        selected_category = self.category_var.get()

        for item in self.transactions:
'''

if old not in s:
    raise SystemExit("Could not locate search filtering section. No changes made.")

s = s.replace(old, new, 1)

old = '''            if query and query not in searchable:
                continue

            self.table.insert(
'''

new = '''            if query and query not in searchable:
                continue

            if selected_category != "ALL" and kind != selected_category:
                continue

            self.table.insert(
'''

if old not in s:
    raise SystemExit("Could not locate table filtering section. No changes made.")

s = s.replace(old, new, 1)

old = '''        self.table.tag_configure("UNCLASSIFIED", foreground="#64748b")
'''

new = '''        self.table.tag_configure("UNCLASSIFIED", foreground="#64748b")
        self.table.tag_configure("WITHDRAWAL", foreground="#b45309")
        self.table.tag_configure("DEPOSIT", foreground="#0f766e")
        self.table.tag_configure("PAYBILL", foreground="#7c3aed")
        self.table.tag_configure("BUY_GOODS", foreground="#2563eb")
        self.table.tag_configure("AIRTIME", foreground="#be185d")
'''

if old not in s:
    raise SystemExit("Could not locate table colour settings. No changes made.")

s = s.replace(old, new, 1)

p.write_text(s, encoding="utf-8")
print("Category filter and table classification updated.")
