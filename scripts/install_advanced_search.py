from pathlib import Path
from datetime import datetime
import shutil

p = Path("app/desktop_app.py")
source = p.read_text(encoding="utf-8")

if "def apply_amount_filter(self):" in source:
    raise SystemExit("Amount filters already exist. No changes made.")

# 1. Add amount filter controls.
date_anchor = '''        ttk.Button(date_filter_frame, text="Clear Dates",
                   command=self.clear_date_filter).pack(side="left", padx=5)

        table_frame = tk.Frame(body, bg="white")
'''

if date_anchor not in source:
    raise SystemExit("Date filter insertion point not found.")

amount_controls = '''        ttk.Button(date_filter_frame, text="Clear Dates",
                   command=self.clear_date_filter).pack(side="left", padx=5)

        amount_filter_frame = tk.Frame(body, bg="#f3f6fb")
        amount_filter_frame.pack(fill="x", pady=(0, 10))

        self.min_amount_var = tk.StringVar()
        self.max_amount_var = tk.StringVar()
        self.min_amount_filter = None
        self.max_amount_filter = None

        tk.Label(
            amount_filter_frame,
            text="MIN AMOUNT (KES)",
            bg="#f3f6fb",
            fg="#64748b",
            font=("Segoe UI", 8, "bold")
        ).pack(side="left")

        tk.Entry(
            amount_filter_frame,
            textvariable=self.min_amount_var,
            width=14
        ).pack(side="left", padx=(5, 15), ipady=4)

        tk.Label(
            amount_filter_frame,
            text="MAX AMOUNT (KES)",
            bg="#f3f6fb",
            fg="#64748b",
            font=("Segoe UI", 8, "bold")
        ).pack(side="left")

        tk.Entry(
            amount_filter_frame,
            textvariable=self.max_amount_var,
            width=14
        ).pack(side="left", padx=5, ipady=4)

        ttk.Button(
            amount_filter_frame,
            text="Apply Amounts",
            command=self.apply_amount_filter
        ).pack(side="left", padx=5)

        ttk.Button(
            amount_filter_frame,
            text="Clear Amounts",
            command=self.clear_amount_filter
        ).pack(side="left", padx=5)

        table_frame = tk.Frame(body, bg="white")
'''

source = source.replace(date_anchor, amount_controls, 1)

# 2. Include separately stored phone numbers in search.
old_search = '            searchable = f"{reference} {kind} {person} {message}".lower()'
new_search = '''            phone = item.get("phone_number") or ""
            searchable = (
                f"{reference} {kind} {person} {phone} {message}"
            ).lower()'''

if old_search not in source:
    raise SystemExit("Search expression not found.")

source = source.replace(old_search, new_search, 1)

# 3. Apply the selected amount range.
amount_anchor = '''            if end_date and (not record_day or record_day > end_date):
                continue

            self.table.insert(
'''

amount_logic = '''            if end_date and (not record_day or record_day > end_date):
                continue

            if (
                self.min_amount_filter is not None
                and amount < self.min_amount_filter
            ):
                continue

            if (
                self.max_amount_filter is not None
                and amount > self.max_amount_filter
            ):
                continue

            self.table.insert(
'''

if amount_anchor not in source:
    raise SystemExit("Transaction filtering insertion point not found.")

source = source.replace(amount_anchor, amount_logic, 1)

# 4. Add validation and clear methods.
date_method_anchor = "    def apply_date_filter(self):"

if date_method_anchor not in source:
    raise SystemExit("Date validation method not found.")

amount_methods = '''    def apply_amount_filter(self):
        minimum_text = self.min_amount_var.get().strip()
        maximum_text = self.max_amount_var.get().strip()

        try:
            minimum = float(minimum_text) if minimum_text else None
            maximum = float(maximum_text) if maximum_text else None

            if minimum is not None and minimum < 0:
                raise ValueError("Minimum amount cannot be negative.")

            if maximum is not None and maximum < 0:
                raise ValueError("Maximum amount cannot be negative.")

            if (
                minimum is not None
                and maximum is not None
                and minimum > maximum
            ):
                raise ValueError(
                    "Minimum amount cannot exceed maximum amount."
                )

        except ValueError as error:
            messagebox.showerror(
                "Invalid Amount Filter",
                "Enter valid non-negative amounts.\\n" + str(error)
            )
            return

        self.min_amount_filter = minimum
        self.max_amount_filter = maximum
        self.show_rows()

    def clear_amount_filter(self):
        self.min_amount_var.set("")
        self.max_amount_var.set("")
        self.min_amount_filter = None
        self.max_amount_filter = None
        self.show_rows()

'''

source = source.replace(
    date_method_anchor,
    amount_methods + date_method_anchor,
    1
)

# 5. Save a complete original-file backup before modifying.
backup_path = Path(
    "app/desktop_app_before_advanced_search_" +
    datetime.now().strftime("%Y%m%d_%H%M%S") + ".py"
)

shutil.copy2(p, backup_path)
p.write_text(source, encoding="utf-8")

print("Advanced transaction search installed.")
print(f"Original application backup: {backup_path}")
