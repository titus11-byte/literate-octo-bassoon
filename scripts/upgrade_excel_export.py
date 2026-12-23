from pathlib import Path
import shutil

path = Path("app/desktop_app.py")
source = path.read_text(encoding="utf-8")

backup = Path("app/desktop_app_before_excel_export.py")
shutil.copy2(path, backup)

button_anchor = '''        ttk.Button(toolbar, text="Export PDF",
                    command=self.export_pdf_report).pack(side="left", padx=4)
'''

button_replacement = button_anchor + '''
        ttk.Button(toolbar, text="Export Excel",
                   command=self.export_excel).pack(side="left", padx=4)
'''

if "def export_excel(self):" in source:
    raise SystemExit("Excel export already exists. No changes made.")

if button_anchor not in source:
    raise SystemExit("Could not locate the PDF export button. No changes made.")

source = source.replace(button_anchor, button_replacement, 1)

method = r'''
    def export_excel(self):
        if not self.transactions:
            messagebox.showinfo(
                "Excel Export",
                "There are no transactions to export."
            )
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
            from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
            from openpyxl.worksheet.table import Table, TableStyleInfo
            from openpyxl.utils import get_column_letter

            workbook = Workbook()

            navy = "102A43"
            blue = "1F4E78"
            light_blue = "D9EAF7"
            white = "FFFFFF"
            grey = "526579"

            header_fill = PatternFill("solid", fgColor=navy)
            section_fill = PatternFill("solid", fgColor=blue)
            thin_border = Border(
                bottom=Side(style="thin", color="D9E2EC")
            )

            # SHEET 1: TRANSACTIONS
            ws = workbook.active
            ws.title = "Transactions"

            headers = [
                "Reference",
                "Type",
                "Amount (KES)",
                "Transaction Cost (KES)",
                "Account Balance (KES)",
                "Sender/Recipient",
                "Date and Time (EAT)",
                "Original SMS"
            ]

            ws.append(["M-PESA PERSONAL FINANCIAL RECORD"])
            ws.merge_cells("A1:H1")
            ws["A1"].font = Font(
                name="Calibri", size=16, bold=True, color=white
            )
            ws["A1"].fill = header_fill
            ws["A1"].alignment = Alignment(vertical="center")
            ws.row_dimensions[1].height = 30

            ws.append(["Generated:", datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")])
            ws.append([])
            ws.append(headers)

            for cell in ws[4]:
                cell.font = Font(bold=True, color=white)
                cell.fill = header_fill
                cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center",
                    wrap_text=True
                )

            for item in self.transactions:
                ws.append([
                    item.get("transaction_code"),
                    classify(
                        item.get("message"),
                        item.get("transaction_type")
                    ),
                    item.get("amount"),
                    item.get("transaction_cost"),
                    item.get("account_balance"),
                    item.get("recipient") or item.get("phone_number"),
                    local_time(
                        item.get("transaction_date"),
                        item.get("created_at")
                    ),
                    item.get("message")
                ])

            last_row = ws.max_row

            if last_row >= 5:
                table = Table(
                    displayName="MpesaTransactions",
                    ref=f"A4:H{last_row}"
                )
                table.tableStyleInfo = TableStyleInfo(
                    name="TableStyleMedium2",
                    showFirstColumn=False,
                    showLastColumn=False,
                    showRowStripes=True,
                    showColumnStripes=False
                )
                ws.add_table(table)

            ws.freeze_panes = "A5"
            ws.sheet_view.showGridLines = False
            ws.auto_filter.ref = f"A4:H{last_row}"

            widths = [20, 18, 18, 24, 24, 28, 27, 65]
            for index, width in enumerate(widths, 1):
                ws.column_dimensions[get_column_letter(index)].width = width

            for row in range(5, last_row + 1):
                for col in (3, 4, 5):
                    ws.cell(row, col).number_format = '"KES" #,##0.00'
                ws.cell(row, 8).alignment = Alignment(wrap_text=True, vertical="top")
                for cell in ws[row]:
                    cell.border = thin_border

            # Calculate financial totals from the exported records.
            received = 0.0
            spent = 0.0
            category_totals = {}
            category_counts = {}

            for item in self.transactions:
                amount = float(item.get("amount") or 0)
                kind = classify(
                    item.get("message"),
                    item.get("transaction_type")
                )

                category_totals[kind] = category_totals.get(kind, 0.0) + amount
                category_counts[kind] = category_counts.get(kind, 0) + 1

                if kind in ("RECEIVED", "DEPOSIT"):
                    received += amount
                elif kind in (
                    "SENT", "WITHDRAWAL", "PAYBILL",
                    "BUY_GOODS", "AIRTIME"
                ):
                    spent += amount

            total_value = received + spent
            count = len(self.transactions)
            average = (
                sum(float(item.get("amount") or 0) for item in self.transactions)
                / count
            )
            largest = max(
                float(item.get("amount") or 0)
                for item in self.transactions
            )

            # SHEET 2: FINANCIAL SUMMARY
            summary = workbook.create_sheet("Financial Summary")
            summary.sheet_view.showGridLines = False

            summary.append(["M-PESA FINANCIAL SUMMARY"])
            summary.merge_cells("A1:C1")
            summary["A1"].font = Font(size=16, bold=True, color=white)
            summary["A1"].fill = header_fill
            summary.row_dimensions[1].height = 30

            summary.append(["Metric", "Value", "Unit"])
            for cell in summary[2]:
                cell.font = Font(bold=True, color=white)
                cell.fill = section_fill

            metrics = [
                ("Total Transactions", count, "Transactions"),
                ("Total Transaction Value", total_value, "KES"),
                ("Money Received", received, "KES"),
                ("Money Spent", spent, "KES"),
                ("Net Cash Flow", received - spent, "KES"),
                ("Average Transaction", average, "KES"),
                ("Largest Transaction", largest, "KES")
            ]

            for metric in metrics:
                summary.append(list(metric))

            for row in range(3, 10):
                summary.cell(row, 2).number_format = '"KES" #,##0.00'
                summary.cell(row, 1).border = thin_border
                summary.cell(row, 2).border = thin_border

            summary.column_dimensions["A"].width = 32
            summary.column_dimensions["B"].width = 22
            summary.column_dimensions["C"].width = 18
            summary.freeze_panes = "A3"

            # SHEET 3: CATEGORY BREAKDOWN
            categories = workbook.create_sheet("Category Breakdown")
            categories.sheet_view.showGridLines = False

            categories.append(["TRANSACTION CATEGORY BREAKDOWN"])
            categories.merge_cells("A1:C1")
            categories["A1"].font = Font(size=16, bold=True, color=white)
            categories["A1"].fill = header_fill
            categories.row_dimensions[1].height = 30

            categories.append(["Category", "Transaction Count", "Total Value (KES)"])
            for cell in categories[2]:
                cell.font = Font(bold=True, color=white)
                cell.fill = section_fill

            for kind in sorted(category_counts):
                categories.append([
                    kind,
                    category_counts[kind],
                    category_totals[kind]
                ])

            for row in range(3, categories.max_row + 1):
                categories.cell(row, 3).number_format = '"KES" #,##0.00'
                for cell in categories[row]:
                    cell.border = thin_border

            categories.column_dimensions["A"].width = 24
            categories.column_dimensions["B"].width = 24
            categories.column_dimensions["C"].width = 25
            categories.freeze_panes = "A3"

            if categories.max_row >= 3:
                category_table = Table(
                    displayName="MpesaCategoryBreakdown",
                    ref=f"A2:C{categories.max_row}"
                )
                category_table.tableStyleInfo = TableStyleInfo(
                    name="TableStyleMedium2",
                    showRowStripes=True
                )
                categories.add_table(category_table)

            workbook.save(destination)

            messagebox.showinfo(
                "Excel Export Successful",
                f"Your professional Excel report has been saved to:\n{destination}"
            )

        except Exception as error:
            messagebox.showerror(
                "Excel Export Failed",
                str(error)
            )

'''

anchor = "    def export_csv(self):"
if anchor not in source:
    raise SystemExit("Could not locate CSV export method. No changes made.")

source = source.replace(anchor, method + anchor, 1)

path.write_text(source, encoding="utf-8")

print("Professional Excel export installed.")
print("Application backup:", backup)
