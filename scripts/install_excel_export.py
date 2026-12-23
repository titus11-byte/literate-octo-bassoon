from pathlib import Path
import shutil
from datetime import datetime

p = Path("app/desktop_app.py")
source = p.read_text(encoding="utf-8")

if "def export_excel(self):" in source:
    raise SystemExit("Excel export method already exists. No changes made.")

if 'text="Export Excel"' in source:
    raise SystemExit("Excel button already exists. No changes made.")

lines = source.splitlines(keepends=True)

# Locate the PDF button and its command line.
pdf_index = next(
    (i for i, line in enumerate(lines) if 'text="Export PDF"' in line),
    None
)

if pdf_index is None or pdf_index + 1 >= len(lines):
    raise SystemExit("PDF button could not be identified. No changes made.")

if "export_pdf_report" not in lines[pdf_index + 1]:
    raise SystemExit("PDF button structure differs. No changes made.")

button_indent = lines[pdf_index][:len(lines[pdf_index]) - len(lines[pdf_index].lstrip())]

lines.insert(
    pdf_index + 2,
    button_indent +
    'ttk.Button(toolbar, text="Export Excel", command=self.export_excel).pack(side="left", padx=4)\n'
)

source = "".join(lines)

method = """    def export_excel(self):
        if not self.transactions:
            messagebox.showinfo("Export", "There are no transactions to export.")
            return

        destination = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel Workbook", "*.xlsx")],
            initialfile="mpesa_financial_report.xlsx"
        )

        if not destination:
            return

        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment
            from openpyxl.worksheet.table import Table, TableStyleInfo

            workbook = Workbook()

            # TRANSACTIONS SHEET
            ws = workbook.active
            ws.title = "Transactions"

            ws["A1"] = "M-PESA ANALYTICS PRO"
            ws["A1"].font = Font(size=18, bold=True, color="FFFFFF")
            ws["A1"].fill = PatternFill("solid", fgColor="17365D")
            ws.merge_cells("A1:H1")

            ws["A2"] = "Transaction Records"
            ws["A2"].font = Font(size=12, bold=True)

            headers = [
                "Reference", "Type", "Amount KES",
                "Transaction Cost KES", "Account Balance KES",
                "Sender/Recipient", "Date and Time EAT", "Original SMS"
            ]

            for col, heading in enumerate(headers, 1):
                cell = ws.cell(row=4, column=col, value=heading)
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="1F4E78")
                cell.alignment = Alignment(horizontal="center")

            for row, item in enumerate(self.transactions, 5):
                ws.append([]) if ws.max_row < row - 1 else None
                values = [
                    item.get("transaction_code"),
                    classify(item.get("message", ""), item.get("transaction_type")),
                    item.get("amount"),
                    item.get("transaction_cost"),
                    item.get("account_balance"),
                    item.get("recipient") or item.get("phone_number"),
                    local_time(item.get("transaction_date"), item.get("created_at")),
                    item.get("message")
                ]

                for col, value in enumerate(values, 1):
                    ws.cell(row=row, column=col, value=value)

            last_row = 4 + len(self.transactions)
            table = Table(displayName="TransactionRecords", ref=f"A4:H{last_row}")
            table.tableStyleInfo = TableStyleInfo(
                name="TableStyleMedium2",
                showFirstColumn=False,
                showLastColumn=False,
                showRowStripes=True,
                showColumnStripes=False
            )
            ws.add_table(table)
            ws.freeze_panes = "A5"
            ws.auto_filter.ref = f"A4:H{last_row}"

            widths = [20, 18, 18, 24, 24, 25, 25, 55]
            for col, width in enumerate(widths, 1):
                ws.column_dimensions[chr(64 + col)].width = width

            for row in range(5, last_row + 1):
                for col in (3, 4, 5):
                    ws.cell(row=row, column=col).number_format = '"KES" #,##0.00'

            # CALCULATE FINANCIAL TOTALS
            received = 0.0
            spent = 0.0
            total_value = 0.0
            amounts = []
            categories = {}

            spending_types = {
                "SENT", "WITHDRAWAL", "PAYBILL",
                "BUY_GOODS", "AIRTIME"
            }

            for item in self.transactions:
                amount = float(item.get("amount") or 0)
                transaction_type = classify(
                    item.get("message", ""),
                    item.get("transaction_type")
                )

                total_value += amount
                amounts.append(amount)

                if transaction_type in ("RECEIVED", "DEPOSIT"):
                    received += amount
                elif transaction_type in spending_types:
                    spent += amount

                if transaction_type not in categories:
                    categories[transaction_type] = {"count": 0, "total": 0.0}

                categories[transaction_type]["count"] += 1
                categories[transaction_type]["total"] += amount

            # FINANCIAL SUMMARY SHEET
            summary = workbook.create_sheet("Financial Summary")
            summary["A1"] = "FINANCIAL SUMMARY"
            summary["A1"].font = Font(size=18, bold=True, color="FFFFFF")
            summary["A1"].fill = PatternFill("solid", fgColor="17365D")
            summary.merge_cells("A1:B1")

            summary_data = [
                ("Metric", "Value"),
                ("Total Transactions", len(self.transactions)),
                ("Total Transaction Value (KES)", total_value),
                ("Money Received (KES)", received),
                ("Money Spent (KES)", spent),
                ("Net Cash Flow (KES)", received - spent),
                ("Average Transaction (KES)", total_value / len(amounts)),
                ("Largest Transaction (KES)", max(amounts))
            ]

            for row in summary_data:
                summary.append(row)

            for cell in summary[2]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="1F4E78")

            for row in range(3, 10):
                summary.cell(row=row, column=2).number_format = '"KES" #,##0.00'

            summary.column_dimensions["A"].width = 38
            summary.column_dimensions["B"].width = 25
            summary.freeze_panes = "A3"

            # CATEGORY BREAKDOWN SHEET
            categories_ws = workbook.create_sheet("Category Breakdown")
            categories_ws["A1"] = "TRANSACTION CATEGORY BREAKDOWN"
            categories_ws["A1"].font = Font(size=16, bold=True, color="FFFFFF")
            categories_ws["A1"].fill = PatternFill("solid", fgColor="17365D")
            categories_ws.merge_cells("A1:C1")

            categories_ws.append(["Category", "Transaction Count", "Total Value KES"])

            for cell in categories_ws[2]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="1F4E78")

            for category, details in sorted(categories.items()):
                categories_ws.append([
                    category,
                    details["count"],
                    details["total"]
                ])

            category_last = categories_ws.max_row
            category_table = Table(
                displayName="CategoryBreakdown",
                ref=f"A2:C{category_last}"
            )
            category_table.tableStyleInfo = TableStyleInfo(
                name="TableStyleMedium2",
                showRowStripes=True
            )
            categories_ws.add_table(category_table)
            categories_ws.freeze_panes = "A3"
            categories_ws.column_dimensions["A"].width = 25
            categories_ws.column_dimensions["B"].width = 22
            categories_ws.column_dimensions["C"].width = 25

            for row in range(3, category_last + 1):
                categories_ws.cell(row=row, column=3).number_format = '"KES" #,##0.00'

            workbook.save(destination)

            messagebox.showinfo(
                "Export successful",
                f"Excel financial report saved to:\\n{destination}"
            )

        except Exception as error:
            messagebox.showerror("Excel Export Error", str(error))

"""

anchor = "    def export_csv(self):"

if anchor not in source:
    raise SystemExit("CSV method anchor not found. No changes made.")

source = source.replace(anchor, method + anchor, 1)

backup = Path(
    "app/desktop_app_before_excel_export_" +
    datetime.now().strftime("%Y%m%d_%H%M%S") + ".py"
)
shutil.copy2(p, backup)

p.write_text(source, encoding="utf-8")

print("Excel export button and method installed.")
print(f"Backup created: {backup}")
