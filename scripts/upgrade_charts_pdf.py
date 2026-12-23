from pathlib import Path
import shutil

path = Path("app/desktop_app.py")
source = path.read_text(encoding="utf-8")

backup = Path("app/desktop_app_before_charts_pdf.py")
shutil.copy2(path, backup)

# Add required imports.
imports = '''
from io import BytesIO
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table,
    TableStyle, Image as PDFImage
)
'''

if "from matplotlib.figure import Figure" not in source:
    source = source.replace(
        "from datetime import datetime, timezone, timedelta",
        "from datetime import datetime, timezone, timedelta\n" + imports,
        1
    )

# Add toolbar buttons.
button_anchor = '''command=self.show_advanced_analytics).pack(side="left", padx=4)'''

new_buttons = button_anchor + '''
        ttk.Button(toolbar, text="Financial Charts",
                   command=self.show_financial_charts).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Export PDF",
                   command=self.export_pdf_report).pack(side="left", padx=4)'''

if "command=self.show_financial_charts" not in source:
    if button_anchor not in source:
        raise SystemExit("Could not find the Advanced Analytics toolbar button.")
    source = source.replace(button_anchor, new_buttons, 1)

methods = r'''
    def show_financial_charts(self):
        if not self.transactions:
            messagebox.showinfo("Financial Charts", "No transactions available.")
            return

        categories = {}
        received = 0.0
        spent = 0.0

        for item in self.transactions:
            amount = float(item.get("amount") or 0)
            kind = classify(
                item.get("message"),
                item.get("transaction_type")
            )

            categories[kind] = categories.get(kind, 0) + amount

            if kind in ("RECEIVED", "DEPOSIT"):
                received += amount
            elif kind in (
                "SENT", "WITHDRAWAL", "PAYBILL",
                "BUY_GOODS", "AIRTIME"
            ):
                spent += amount

        window = tk.Toplevel(self.root)
        window.title("M-PESA Financial Charts")
        window.geometry("1100x800")
        window.configure(bg="#f1f5f9")

        header = tk.Frame(window, bg="#102a43", height=75)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="FINANCIAL VISUAL REPORT",
            font=("Segoe UI", 19, "bold"),
            bg="#102a43",
            fg="white"
        ).pack(pady=18)

        chart_area = tk.Frame(window, bg="#f1f5f9")
        chart_area.pack(fill="both", expand=True, padx=15, pady=15)

        category_frame = tk.LabelFrame(
            chart_area,
            text="TRANSACTION VALUE BY CATEGORY",
            font=("Segoe UI", 11, "bold"),
            bg="white",
            fg="#102a43"
        )
        category_frame.pack(fill="both", expand=True, pady=8)

        category_fig = Figure(figsize=(9, 3.2), dpi=100)
        category_ax = category_fig.add_subplot(111)

        names = list(categories.keys())
        values = list(categories.values())

        category_ax.barh(names, values)
        category_ax.set_xlabel("Amount (KES)")
        category_ax.set_title("Transaction Category Breakdown")
        category_ax.grid(axis="x", alpha=0.25)
        category_fig.tight_layout()

        category_canvas = FigureCanvasTkAgg(
            category_fig, master=category_frame
        )
        category_canvas.draw()
        category_canvas.get_tk_widget().pack(
            fill="both", expand=True, padx=8, pady=8
        )

        cashflow_frame = tk.LabelFrame(
            chart_area,
            text="INCOME VERSUS EXPENDITURE",
            font=("Segoe UI", 11, "bold"),
            bg="white",
            fg="#102a43"
        )
        cashflow_frame.pack(fill="both", expand=True, pady=8)

        cashflow_fig = Figure(figsize=(9, 3.0), dpi=100)
        cashflow_ax = cashflow_fig.add_subplot(111)

        cashflow_ax.bar(
            ["Money Received", "Money Spent"],
            [received, spent]
        )
        cashflow_ax.set_ylabel("Amount (KES)")
        cashflow_ax.set_title("Cash Flow Comparison")
        cashflow_ax.grid(axis="y", alpha=0.25)
        cashflow_fig.tight_layout()

        cashflow_canvas = FigureCanvasTkAgg(
            cashflow_fig, master=cashflow_frame
        )
        cashflow_canvas.draw()
        cashflow_canvas.get_tk_widget().pack(
            fill="both", expand=True, padx=8, pady=8
        )

        tk.Label(
            window,
            text=(
                f"RECEIVED: KES {received:,.2f}     "
                f"SPENT: KES {spent:,.2f}     "
                f"NET: KES {received-spent:,.2f}"
            ),
            font=("Segoe UI", 11, "bold"),
            bg="#102a43",
            fg="white",
            pady=12
        ).pack(fill="x")

    def export_pdf_report(self):
        if not self.transactions:
            messagebox.showinfo(
                "PDF Report",
                "There are no transactions to include in the report."
            )
            return

        destination = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF documents", "*.pdf")],
            initialfile="mpesa_financial_report.pdf"
        )

        if not destination:
            return

        try:
            records = []
            categories = {}
            daily = {}
            received = 0.0
            spent = 0.0
            costs = 0.0
            total = 0.0

            for item in self.transactions:
                amount = float(item.get("amount") or 0)
                cost = float(item.get("transaction_cost") or 0)

                kind = classify(
                    item.get("message"),
                    item.get("transaction_type")
                )

                date_value = (
                    item.get("transaction_date")
                    or item.get("created_at")
                )
                date_text = local_time(
                    item.get("transaction_date"),
                    item.get("created_at")
                )
                day = str(date_value)[:10] if date_value else "Unknown"

                person = (
                    item.get("recipient")
                    or item.get("phone_number")
                    or "Not identified"
                )

                records.append({
                    "reference": item.get("transaction_code") or "N/A",
                    "type": kind,
                    "amount": amount,
                    "person": person,
                    "date": date_text
                })

                categories[kind] = categories.get(kind, 0) + amount
                total += amount
                costs += cost

                if day != "Unknown":
                    daily[day] = daily.get(day, 0) + amount

                if kind in ("RECEIVED", "DEPOSIT"):
                    received += amount
                elif kind in (
                    "SENT", "WITHDRAWAL", "PAYBILL",
                    "BUY_GOODS", "AIRTIME"
                ):
                    spent += amount

            average = total / len(records) if records else 0
            largest = max(
                records,
                key=lambda record: record["amount"],
                default=None
            )

            latest_balance = next(
                (
                    item.get("account_balance")
                    for item in self.transactions
                    if item.get("account_balance") is not None
                ),
                None
            )

            document = SimpleDocTemplate(
                destination,
                pagesize=landscape(letter),
                rightMargin=35,
                leftMargin=35,
                topMargin=35,
                bottomMargin=35
            )

            styles = getSampleStyleSheet()
            story = []

            title_style = ParagraphStyle(
                "ReportTitle",
                parent=styles["Title"],
                textColor=colors.HexColor("#102a43"),
                fontSize=22,
                spaceAfter=8
            )

            story.append(Paragraph(
                "M-PESA FINANCIAL ANALYTICS REPORT",
                title_style
            ))
            story.append(Paragraph(
                "Personal transaction archive and financial overview",
                styles["Normal"]
            ))
            story.append(Paragraph(
                "Generated: " + datetime.now().strftime("%d %B %Y, %H:%M"),
                styles["Normal"]
            ))
            story.append(Spacer(1, 18))

            story.append(Paragraph(
                "1. FINANCIAL OVERVIEW",
                styles["Heading2"]
            ))

            overview = [
                ["Metric", "Value", "Metric", "Value"],
                ["Total transactions", str(len(records)),
                 "Total transaction value", f"KES {total:,.2f}"],
                ["Money received", f"KES {received:,.2f}",
                 "Money spent", f"KES {spent:,.2f}"],
                ["Net cash flow", f"KES {received-spent:,.2f}",
                 "Transaction costs", f"KES {costs:,.2f}"],
                ["Average transaction", f"KES {average:,.2f}",
                 "Largest transaction",
                 f"KES {largest['amount']:,.2f}" if largest else "N/A"],
                ["Latest recorded balance",
                 f"KES {float(latest_balance):,.2f}"
                 if latest_balance is not None else "Not recorded yet",
                 "Unrecorded balances", "Not estimated"]
            ]

            table = Table(
                overview,
                colWidths=[145, 145, 145, 145]
            )
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#102a43")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f1f5f9")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE")
            ]))
            story.append(table)
            story.append(Spacer(1, 18))

            story.append(Paragraph(
                "2. TRANSACTION CATEGORY BREAKDOWN",
                styles["Heading2"]
            ))

            category_rows = [["Category", "Total Value (KES)", "Transactions"]]
            for kind, value in sorted(categories.items()):
                count = sum(1 for record in records if record["type"] == kind)
                category_rows.append([kind, f"{value:,.2f}", str(count)])

            category_table = Table(
                category_rows,
                colWidths=[200, 200, 150]
            )
            category_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 7)
            ]))
            story.append(category_table)
            story.append(Spacer(1, 18))

            # Create a category chart for the PDF.
            category_figure = Figure(figsize=(8, 2.5), dpi=110)
            category_axis = category_figure.add_subplot(111)
            category_axis.barh(
                list(categories.keys()),
                list(categories.values())
            )
            category_axis.set_title("Transaction Value by Category")
            category_axis.set_xlabel("KES")
            category_axis.grid(axis="x", alpha=0.25)
            category_figure.tight_layout()

            category_image = BytesIO()
            category_figure.savefig(
                category_image, format="png", dpi=120
            )
            category_image.seek(0)

            story.append(Paragraph(
                "3. VISUAL FINANCIAL ANALYSIS",
                styles["Heading2"]
            ))
            story.append(PDFImage(
                category_image, width=6.8*inch, height=2.2*inch
            ))
            story.append(Spacer(1, 12))

            cashflow_figure = Figure(figsize=(8, 2.5), dpi=110)
            cashflow_axis = cashflow_figure.add_subplot(111)
            cashflow_axis.bar(
                ["Money Received", "Money Spent"],
                [received, spent]
            )
            cashflow_axis.set_title("Income Versus Expenditure")
            cashflow_axis.set_ylabel("KES")
            cashflow_axis.grid(axis="y", alpha=0.25)
            cashflow_figure.tight_layout()

            cashflow_image = BytesIO()
            cashflow_figure.savefig(
                cashflow_image, format="png", dpi=120
            )
            cashflow_image.seek(0)

            story.append(PDFImage(
                cashflow_image, width=6.8*inch, height=2.2*inch
            ))
            story.append(Spacer(1, 18))

            story.append(Paragraph(
                "4. DAILY TRANSACTION ACTIVITY",
                styles["Heading2"]
            ))

            if daily:
                daily_rows = [["Date", "Total transaction value (KES)"]]
                for day, value in sorted(daily.items()):
                    daily_rows.append([day, f"{value:,.2f}"])

                daily_table = Table(
                    daily_rows,
                    colWidths=[200, 250]
                )
                daily_table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#102a43")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 7)
                ]))
                story.append(daily_table)
            else:
                story.append(Paragraph(
                    "Transaction dates are not available.",
                    styles["Normal"]
                ))

            story.append(Spacer(1, 18))
            story.append(Paragraph(
                "5. TOP FIVE TRANSACTIONS",
                styles["Heading2"]
            ))

            top_rows = [[
                "Reference", "Type", "Amount (KES)",
                "Sender/Recipient", "Date and Time"
            ]]

            for record in sorted(
                records,
                key=lambda record: record["amount"],
                reverse=True
            )[:5]:
                top_rows.append([
                    record["reference"],
                    record["type"],
                    f"{record['amount']:,.2f}",
                    str(record["person"])[:35],
                    str(record["date"])[:25]
                ])

            top_table = Table(
                top_rows,
                colWidths=[90, 90, 95, 180, 140],
                repeatRows=1
            )
            top_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 7),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE")
            ]))
            story.append(top_table)
            story.append(Spacer(1, 20))

            story.append(Paragraph(
                "This report was generated from the locally stored transaction "
                "records in M-PESA Analytics Pro. It is a personal record and "
                "not an official Safaricom statement.",
                styles["Italic"]
            ))

            document.build(story)

            messagebox.showinfo(
                "PDF Export Successful",
                f"Financial report saved successfully:\n{destination}"
            )

        except Exception as error:
            messagebox.showerror(
                "PDF Export Error",
                str(error)
            )

'''

if "def show_financial_charts(self):" not in source:
    marker = "    def export_csv(self):"
    if marker not in source:
        raise SystemExit("Could not find export_csv insertion point.")
    source = source.replace(marker, methods + marker, 1)

path.write_text(source, encoding="utf-8")
print("Financial Charts and PDF Report features added.")
print(f"Backup created: {backup}")
