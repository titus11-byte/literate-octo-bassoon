from pathlib import Path
import shutil

path = Path("app/desktop_app.py")
source = path.read_text(encoding="utf-8")

backup = Path("app/desktop_app_before_professional_dashboard.py")
shutil.copy2(path, backup)

# Add a dedicated dashboard button row.
anchor = '''        backup_bar = tk.Frame(body, bg="#f3f6fb")
        backup_bar.pack(fill="x", pady=(0, 12))
'''

dashboard_row = '''        dashboard_bar = tk.Frame(body, bg="#f3f6fb")
        dashboard_bar.pack(fill="x", pady=(0, 10))

        ttk.Button(
            dashboard_bar,
            text="Professional Financial Dashboard",
            command=self.show_professional_dashboard
        ).pack(side="left", padx=5)

''' + anchor

if "command=self.show_professional_dashboard" not in source:
    if anchor not in source:
        raise SystemExit("Could not find the database protection row.")
    source = source.replace(anchor, dashboard_row, 1)

method = r'''
    def show_professional_dashboard(self):
        if not self.transactions:
            messagebox.showinfo(
                "Professional Dashboard",
                "No transaction records are available."
            )
            return

        monthly = {}
        daily = {}
        category_values = {}
        category_counts = {}

        total = 0.0
        received = 0.0
        spent = 0.0
        costs = 0.0
        amounts = []

        for item in self.transactions:
            amount = float(item.get("amount") or 0)
            cost = float(item.get("transaction_cost") or 0)

            kind = classify(
                item.get("message"),
                item.get("transaction_type")
            )

            total += amount
            costs += cost
            amounts.append(amount)

            category_values[kind] = (
                category_values.get(kind, 0) + amount
            )
            category_counts[kind] = (
                category_counts.get(kind, 0) + 1
            )

            if kind in ("RECEIVED", "DEPOSIT"):
                received += amount
            elif kind in (
                "SENT", "WITHDRAWAL", "PAYBILL",
                "BUY_GOODS", "AIRTIME"
            ):
                spent += amount

            date_value = (
                item.get("transaction_date")
                or item.get("created_at")
            )

            try:
                dt = datetime.fromisoformat(
                    str(date_value).replace("Z", "+00:00")
                )
                day = dt.strftime("%Y-%m-%d")
                month = dt.strftime("%Y-%m")

                if month not in monthly:
                    monthly[month] = {
                        "received": 0.0,
                        "spent": 0.0
                    }

                daily[day] = daily.get(day, 0) + 1

                if kind in ("RECEIVED", "DEPOSIT"):
                    monthly[month]["received"] += amount
                elif kind in (
                    "SENT", "WITHDRAWAL", "PAYBILL",
                    "BUY_GOODS", "AIRTIME"
                ):
                    monthly[month]["spent"] += amount

            except (ValueError, TypeError):
                pass

        average = total / len(amounts) if amounts else 0
        largest = max(amounts) if amounts else 0
        net = received - spent

        window = tk.Toplevel(self.root)
        window.title("M-PESA Professional Financial Dashboard")
        window.geometry("1200x850")
        window.minsize(950, 700)
        window.configure(bg="#f1f5f9")

        header = tk.Frame(
            window, bg="#102a43", height=85
        )
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="PROFESSIONAL FINANCIAL DASHBOARD",
            font=("Segoe UI", 20, "bold"),
            bg="#102a43",
            fg="white"
        ).pack(anchor="w", padx=25, pady=(15, 2))

        tk.Label(
            header,
            text="Your M-PESA financial performance at a glance",
            font=("Segoe UI", 10),
            bg="#102a43",
            fg="#a9d6e5"
        ).pack(anchor="w", padx=26)

        metrics = tk.Frame(window, bg="#f1f5f9")
        metrics.pack(fill="x", padx=15, pady=15)

        metric_data = [
            ("TOTAL VALUE", f"KES {total:,.2f}", "#1d4ed8"),
            ("NET CASH FLOW", f"KES {net:,.2f}", "#087f5b" if net >= 0 else "#c2410c"),
            ("AVERAGE TRANSACTION", f"KES {average:,.2f}", "#6d28d9"),
            ("LARGEST TRANSACTION", f"KES {largest:,.2f}", "#0f766e")
        ]

        for heading, value, color in metric_data:
            card = tk.Frame(
                metrics,
                bg="white",
                highlightbackground="#dce4ed",
                highlightthickness=1
            )
            card.pack(
                side="left",
                fill="both",
                expand=True,
                padx=5
            )

            tk.Label(
                card,
                text=heading,
                font=("Segoe UI", 9, "bold"),
                bg="white",
                fg="#64748b"
            ).pack(anchor="w", padx=12, pady=(12, 5))

            tk.Label(
                card,
                text=value,
                font=("Segoe UI", 15, "bold"),
                bg="white",
                fg=color
            ).pack(anchor="w", padx=12, pady=(0, 12))

        summary = tk.Frame(window, bg="#f1f5f9")
        summary.pack(fill="x", padx=20, pady=(0, 10))

        tk.Label(
            summary,
            text=(
                f"RECEIVED: KES {received:,.2f}     "
                f"SPENT: KES {spent:,.2f}     "
                f"RECORDED COSTS: KES {costs:,.2f}     "
                f"TRANSACTIONS: {len(self.transactions)}"
            ),
            font=("Segoe UI", 10, "bold"),
            bg="#e2e8f0",
            fg="#102a43",
            padx=12,
            pady=12
        ).pack(fill="x")

        chart_frame = tk.LabelFrame(
            window,
            text="FINANCIAL PERFORMANCE AND ACTIVITY",
            font=("Segoe UI", 11, "bold"),
            bg="white",
            fg="#102a43"
        )
        chart_frame.pack(
            fill="both",
            expand=True,
            padx=15,
            pady=(0, 15)
        )

        figure = Figure(figsize=(11, 6.2), dpi=100)
        figure.patch.set_facecolor("white")

        ax1 = figure.add_subplot(221)
        ax2 = figure.add_subplot(222)
        ax3 = figure.add_subplot(223)
        ax4 = figure.add_subplot(224)

        # Monthly income and expenditure.
        months = sorted(monthly.keys())

        if months:
            positions = list(range(len(months)))
            width = 0.36

            ax1.bar(
                [p - width / 2 for p in positions],
                [monthly[m]["received"] for m in months],
                width,
                label="Received"
            )
            ax1.bar(
                [p + width / 2 for p in positions],
                [monthly[m]["spent"] for m in months],
                width,
                label="Spent"
            )

            ax1.set_xticks(positions)
            ax1.set_xticklabels(months, rotation=30, ha="right")
            ax1.legend()
        else:
            ax1.text(0.5, 0.5, "No dated monthly records",
                     ha="center", va="center",
                     transform=ax1.transAxes)

        ax1.set_title("Monthly Income vs Expenditure")
        ax1.set_ylabel("KES")
        ax1.grid(axis="y", alpha=0.2)

        # Transaction category distribution.
        pie_data = {
            k: v for k, v in category_values.items() if v > 0
        }

        if pie_data:
            ax2.pie(
                list(pie_data.values()),
                labels=list(pie_data.keys()),
                autopct="%1.1f%%",
                startangle=90
            )
        else:
            ax2.text(0.5, 0.5, "No category values",
                     ha="center", va="center",
                     transform=ax2.transAxes)

        ax2.set_title("Transaction Value Distribution")

        # Daily transaction activity.
        days = sorted(daily.keys())[-10:]

        if days:
            ax3.plot(
                days,
                [daily[d] for d in days],
                marker="o",
                linewidth=2
            )
            ax3.set_xticks(range(len(days)))
            ax3.set_xticklabels(days, rotation=35, ha="right")
            ax3.set_ylabel("Transactions")
        else:
            ax3.text(0.5, 0.5, "No dated activity",
                     ha="center", va="center",
                     transform=ax3.transAxes)

        ax3.set_title("Daily Transaction Activity (Last 10 Dates)")
        ax3.grid(alpha=0.2)

        # Category transaction counts.
        count_items = sorted(
            category_counts.items(),
            key=lambda pair: pair[1],
            reverse=True
        )

        if count_items:
            ax4.barh(
                [x[0] for x in count_items],
                [x[1] for x in count_items]
            )
            ax4.invert_yaxis()
        else:
            ax4.text(0.5, 0.5, "No transaction categories",
                     ha="center", va="center",
                     transform=ax4.transAxes)

        ax4.set_title("Number of Transactions by Category")
        ax4.set_xlabel("Transaction count")
        ax4.grid(axis="x", alpha=0.2)

        figure.tight_layout(pad=3)

        chart_canvas = FigureCanvasTkAgg(
            figure,
            master=chart_frame
        )
        chart_canvas.draw()
        chart_canvas.get_tk_widget().pack(
            fill="both",
            expand=True,
            padx=8,
            pady=8
        )

        footer = tk.Label(
            window,
            text=(
                "M-PESA Analytics Pro | "
                "Personal financial records | "
                "Missing values are not estimated"
            ),
            bg="#102a43",
            fg="white",
            font=("Segoe UI", 9),
            pady=10
        )
        footer.pack(fill="x")

'''

if "def show_professional_dashboard(self):" not in source:
    marker = "    def show_monthly_chart(self):"
    if marker not in source:
        raise SystemExit("Could not find monthly chart insertion point.")
    source = source.replace(marker, method + marker, 1)

path.write_text(source, encoding="utf-8")

print("Professional Financial Dashboard added successfully.")
print(f"Backup created: {backup}")
