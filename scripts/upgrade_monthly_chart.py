from pathlib import Path

p = Path("app/desktop_app.py")
s = p.read_text(encoding="utf-8-sig")

button_anchor = '        ttk.Button(toolbar, text="Export CSV", command=self.export_csv).pack(side="left", padx=4)\n'

button_new = button_anchor + '        ttk.Button(toolbar, text="Monthly Chart", command=self.show_monthly_chart).pack(side="left", padx=4)\n'

if button_anchor not in s:
    raise SystemExit("Export button not found. No changes applied.")

if "def show_monthly_chart(self):" in s:
    raise SystemExit("Monthly chart already exists. No changes applied.")

s = s.replace(button_anchor, button_new, 1)

method = '''
    def show_monthly_chart(self):
        monthly = {}

        for item in self.transactions:
            kind = classify(item["message"], item.get("transaction_type"))
            amount = float(item["amount"] or 0)

            date_value = item.get("transaction_date") or item.get("created_at")

            try:
                dt = datetime.fromisoformat(str(date_value))
                month = dt.strftime("%Y-%m")
            except (ValueError, TypeError):
                month = "Unknown"

            if month not in monthly:
                monthly[month] = {"received": 0.0, "spent": 0.0}

            if kind in ("RECEIVED", "DEPOSIT"):
                monthly[month]["received"] += amount
            elif kind in ("SENT", "WITHDRAWAL", "PAYBILL", "BUY_GOODS", "AIRTIME"):
                monthly[month]["spent"] += amount

        if not monthly:
            messagebox.showinfo("Monthly Chart", "No transaction data available.")
            return

        window = tk.Toplevel(self.root)
        window.title("M-PESA Monthly Financial Analysis")
        window.geometry("1000x650")
        window.configure(bg="#f3f6fb")

        tk.Label(
            window,
            text="MONTHLY FINANCIAL PERFORMANCE",
            font=("Segoe UI", 19, "bold"),
            bg="#f3f6fb",
            fg="#102a43"
        ).pack(pady=(20, 5))

        tk.Label(
            window,
            text="Received versus spent | Amounts in Kenya Shillings",
            font=("Segoe UI", 10),
            bg="#f3f6fb",
            fg="#64748b"
        ).pack(pady=(0, 15))

        legend = tk.Frame(window, bg="#f3f6fb")
        legend.pack()

        tk.Label(legend, text="■ Received", fg="#087f5b",
                 bg="#f3f6fb", font=("Segoe UI", 10, "bold")).pack(side="left", padx=15)
        tk.Label(legend, text="■ Spent", fg="#c2410c",
                 bg="#f3f6fb", font=("Segoe UI", 10, "bold")).pack(side="left", padx=15)

        canvas = tk.Canvas(
            window,
            width=940,
            height=400,
            bg="white",
            highlightthickness=1,
            highlightbackground="#dce4ed"
        )
        canvas.pack(padx=25, pady=20, fill="both", expand=True)

        months = sorted(monthly.keys())
        max_value = max(
            [max(v["received"], v["spent"]) for v in monthly.values()] + [1]
        )

        chart_left = 85
        chart_right = 900
        chart_top = 45
        chart_bottom = 320
        chart_height = chart_bottom - chart_top

        for i in range(5):
            y = chart_bottom - (chart_height * i / 4)
            value = max_value * i / 4

            canvas.create_line(chart_left, y, chart_right, y, fill="#e2e8f0")
            canvas.create_text(
                chart_left - 12, y,
                text=f"{value:,.0f}",
                anchor="e",
                fill="#64748b",
                font=("Segoe UI", 8)
            )

        group_width = (chart_right - chart_left) / len(months)
        bar_width = min(35, group_width * 0.3)

        for index, month in enumerate(months):
            values = monthly[month]
            center = chart_left + group_width * (index + 0.5)

            for offset, key, color in [
                (-bar_width / 2, "received", "#087f5b"),
                (bar_width / 2, "spent", "#c2410c")
            ]:
                amount = values[key]
                height = amount / max_value * chart_height
                x1 = center + offset - bar_width / 2
                x2 = center + offset + bar_width / 2
                y1 = chart_bottom - height

                canvas.create_rectangle(
                    x1, y1, x2, chart_bottom,
                    fill=color,
                    outline=""
                )

                if amount > 0:
                    canvas.create_text(
                        (x1 + x2) / 2,
                        max(chart_top - 5, y1 - 12),
                        text=f"{amount:,.0f}",
                        fill="#172033",
                        font=("Segoe UI", 8, "bold")
                    )

            canvas.create_text(
                center,
                chart_bottom + 22,
                text=month,
                fill="#172033",
                font=("Segoe UI", 9, "bold")
            )

        summary = tk.Frame(window, bg="white")
        summary.pack(fill="x", padx=25, pady=(0, 20))

        total_received = sum(v["received"] for v in monthly.values())
        total_spent = sum(v["spent"] for v in monthly.values())
        net = total_received - total_spent

        for heading, value, color in [
            ("TOTAL RECEIVED", total_received, "#087f5b"),
            ("TOTAL SPENT", total_spent, "#c2410c"),
            ("NET CASH FLOW", net, "#1d4ed8")
        ]:
            card = tk.Frame(summary, bg="white")
            card.pack(side="left", expand=True, fill="x", padx=10, pady=12)

            tk.Label(
                card, text=heading,
                bg="white", fg="#64748b",
                font=("Segoe UI", 9, "bold")
            ).pack()

            tk.Label(
                card, text=f"KES {value:,.2f}",
                bg="white", fg=color,
                font=("Segoe UI", 15, "bold")
            ).pack(pady=5)

'''

anchor = '    def export_csv(self):\n'

if anchor not in s:
    raise SystemExit("Export function not found. No changes applied.")

s = s.replace(anchor, method + anchor, 1)

p.write_text(s, encoding="utf-8")
print("Monthly financial chart installed successfully.")
