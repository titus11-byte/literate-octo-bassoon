from pathlib import Path
from datetime import datetime
import shutil
import py_compile

p = Path("app/desktop_app.py")
source = p.read_text(encoding="utf-8")

if "self.sort_column" in source:
    raise SystemExit("Sorting settings already exist. Stopping safely.")

old_headings = '''        for col in columns:
            self.table.heading(col, text=headings[col])
            self.table.column(col, width=widths[col], anchor="w")
'''

new_headings = '''        for col in columns:
            self.table.heading(
                col,
                text=headings[col],
                command=lambda c=col: self.sort_transactions(c)
            )
            self.table.column(col, width=widths[col], anchor="w")
'''

if source.count(old_headings) != 1:
    raise SystemExit("STOP: Table heading section did not match.")

init_anchor = "        self.build_interface()"
if source.count(init_anchor) != 1:
    raise SystemExit("STOP: Initialization section did not match.")

if "def show_rows(self):" not in source:
    raise SystemExit("STOP: show_rows() missing.")

if "def show_professional_dashboard(self):" not in source:
    raise SystemExit("STOP: Dashboard method missing.")

# Apply preliminary replacements BEFORE calculating method positions.
source = source.replace(old_headings, new_headings, 1)

source = source.replace(
    init_anchor,
    '''        self.sort_column = None
        self.sort_reverse = False

        self.build_interface()''',
    1
)

# Recalculate positions after replacements.
start = source.index("    def show_rows(self):")
end = source.index("    def show_professional_dashboard(self):", start)

new_show_rows = '''    def show_rows(self):
        for row in self.table.get_children():
            self.table.delete(row)

        query = self.search_var.get().strip().lower()
        selected_category = self.category_var.get()
        start_date = self.start_date_var.get().strip()
        end_date = self.end_date_var.get().strip()

        filtered_rows = []

        for item in self.transactions:
            message = item["message"] or ""
            kind = classify(message, item.get("transaction_type"))
            reference = item["transaction_code"] or "N/A"
            person = item["recipient"] or item["phone_number"] or "Not identified"
            date = local_time(item["transaction_date"], item["created_at"])
            amount = float(item["amount"] or 0)

            phone = item.get("phone_number") or ""
            searchable = f"{reference} {kind} {person} {phone} {message}".lower()

            if query and query not in searchable:
                continue

            if selected_category != "ALL" and kind != selected_category:
                continue

            date_value = item.get("transaction_date") or item.get("created_at")
            record_day = str(date_value)[:10] if date_value else ""

            if start_date and (not record_day or record_day < start_date):
                continue
            if end_date and (not record_day or record_day > end_date):
                continue

            if self.min_amount_filter is not None and amount < self.min_amount_filter:
                continue

            if self.max_amount_filter is not None and amount > self.max_amount_filter:
                continue

            sort_values = {
                "reference": str(reference).lower(),
                "type": str(kind).lower(),
                "amount": amount,
                "person": str(person).lower(),
                "date": str(date_value or "")
            }

            filtered_rows.append(
                (item, kind, reference, person, date, amount, sort_values)
            )

        if self.sort_column:
            column = self.sort_column
            filtered_rows.sort(
                key=lambda row: row[6][column],
                reverse=self.sort_reverse
            )

        for item, kind, reference, person, date, amount, _ in filtered_rows:
            self.table.insert(
                "", "end",
                iid=str(item["id"]),
                values=(
                    reference,
                    kind,
                    f"{amount:,.2f}",
                    person,
                    date
                ),
                tags=(kind,)
            )

    def sort_transactions(self, column):
        if column not in ("reference", "type", "amount", "person", "date"):
            return

        if self.sort_column == column:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_column = column
            self.sort_reverse = False

        self.show_rows()

'''

source = source[:start] + new_show_rows + source[end:]

backup = Path(
    "app/desktop_app_before_transaction_sorting_"
    + datetime.now().strftime("%Y%m%d_%H%M%S")
    + ".py"
)

shutil.copy2(p, backup)
p.write_text(source, encoding="utf-8")

try:
    py_compile.compile(str(p), doraise=True)
except Exception as exc:
    shutil.copy2(backup, p)
    raise SystemExit(f"Compilation failed; backup restored. Details: {exc}")

print("Transaction sorting installed successfully.")
print(f"Backup created: {backup}")
print("Compilation successful.")
