from pathlib import Path
from datetime import datetime
import shutil
import py_compile

target = Path("app/desktop_app.py")
source = target.read_text(encoding="utf-8")

if "# Interactive cash-flow date filters" in source:
    raise SystemExit("Date filters already appear to be installed.")

start_anchor = "        # Cash-flow charts use genuine transaction dates only."
end_anchor = "\n\n    def show_financial_charts(self):"

if source.count(start_anchor) != 1:
    raise SystemExit("Could not safely identify the existing chart section.")

if source.count(end_anchor) != 1:
    raise SystemExit("Could not safely identify the end of Transaction Insights.")

backup = target.with_name(
    f"desktop_app_before_date_filters_{datetime.now():%Y%m%d_%H%M%S}.py"
)
shutil.copy2(target, backup)

chart_code = '''        # Interactive cash-flow date filters
        controls = tk.Frame(chart_tab, bg="white")
        controls.pack(fill="x", pady=(0, 10))

        tk.Label(
            controls,
            text="DATE RANGE:",
            bg="white",
            fg="#102a43",
            font=("Segoe UI", 9, "bold")
        ).pack(side="left", padx=(0, 6))

        range_var = tk.StringVar(value="All available dates")

        range_selector = ttk.Combobox(
            controls,
            textvariable=range_var,
            values=(
                "Last 7 days",
                "Last 30 days",
                "Last 90 days",
                "All available dates",
                "Custom range"
            ),
            state="readonly",
            width=20
        )
        range_selector.pack(side="left", padx=4)

        tk.Label(
            controls,
            text="From:",
            bg="white",
            fg="#334e68"
        ).pack(side="left", padx=(10, 3))

        start_entry = tk.Entry(controls, width=12)
        start_entry.pack(side="left", padx=3)
        start_entry.insert(0, "YYYY-MM-DD")

        tk.Label(
            controls,
            text="To:",
            bg="white",
            fg="#334e68"
        ).pack(side="left", padx=(6, 3))

        end_entry = tk.Entry(controls, width=12)
        end_entry.pack(side="left", padx=3)
        end_entry.insert(0, "YYYY-MM-DD")

        chart_status = tk.Label(
            chart_tab,
            text="Preparing cash-flow charts...",
            bg="white",
            fg="#627d98",
            font=("Segoe UI", 9)
        )
        chart_status.pack(anchor="w", pady=(0, 6))

        figure = Figure(figsize=(10, 7.2), dpi=85)
        chart_canvas = FigureCanvasTkAgg(figure, master=chart_tab)
        chart_canvas.get_tk_widget().pack(fill="both", expand=True)

        def render_cash_flow_charts():
            from collections import defaultdict

            selected = range_var.get()
            today = datetime.now().date()
            start_date = None
            end_date = None

            if selected == "Custom range":
                try:
                    start_date = datetime.strptime(
                        start_entry.get().strip(), "%Y-%m-%d"
                    ).date()
                    end_date = datetime.strptime(
                        end_entry.get().strip(), "%Y-%m-%d"
                    ).date()
                except ValueError:
                    messagebox.showwarning(
                        "Invalid dates",
                        "Enter both dates in YYYY-MM-DD format."
                    )
                    return

                if start_date > end_date:
                    messagebox.showwarning(
                        "Invalid date range",
                        "The start date cannot be after the end date."
                    )
                    return

            elif selected in ("Last 7 days", "Last 30 days", "Last 90 days"):
                days = {
                    "Last 7 days": 7,
                    "Last 30 days": 30,
                    "Last 90 days": 90
                }[selected]
                start_date = today - timedelta(days=days - 1)
                end_date = today

            daily_data = defaultdict(
                lambda: {"received": 0.0, "spent": 0.0}
            )
            weekly_data = defaultdict(
                lambda: {"received": 0.0, "spent": 0.0}
            )
            monthly_data = defaultdict(
                lambda: {"received": 0.0, "spent": 0.0}
            )

            included_count = 0

            for item in self.transactions:
                raw_date = item.get("transaction_date")
                if not raw_date:
                    continue

                try:
                    transaction_date = datetime.fromisoformat(
                        str(raw_date).replace("Z", "+00:00")
                    ).date()
                except (ValueError, TypeError):
                    continue

                if start_date and transaction_date < start_date:
                    continue
                if end_date and transaction_date > end_date:
                    continue

                kind = classify(
                    item.get("message"),
                    item.get("transaction_type")
                )

                if kind not in received_types and kind not in spent_types:
                    continue

                try:
                    amount = float(item.get("amount") or 0)
                except (ValueError, TypeError):
                    amount = 0.0

                day_key = transaction_date.isoformat()
                iso = transaction_date.isocalendar()
                week_key = f"{iso.year}-W{iso.week:02d}"
                month_key = transaction_date.strftime("%Y-%m")

                if kind in received_types:
                    daily_data[day_key]["received"] += amount
                    weekly_data[week_key]["received"] += amount
                    monthly_data[month_key]["received"] += amount
                else:
                    daily_data[day_key]["spent"] += amount
                    weekly_data[week_key]["spent"] += amount
                    monthly_data[month_key]["spent"] += amount

                included_count += 1

            figure.clear()

            if included_count == 0:
                axis = figure.add_subplot(111)
                axis.axis("off")
                axis.text(
                    0.5, 0.5,
                    "No dated cash-flow transactions found in this range.",
                    ha="center",
                    va="center",
                    fontsize=12,
                    color="#627d98"
                )
                chart_status.config(
                    text="No matching cash-flow transactions."
                )
                figure.tight_layout()
                chart_canvas.draw()
                return

            axes = [
                figure.add_subplot(311),
                figure.add_subplot(312),
                figure.add_subplot(313)
            ]

            def draw_period(axis, records, title, limit):
                keys = sorted(records.keys())[-limit:]
                positions = list(range(len(keys)))

                received_values = [
                    records[key]["received"] for key in keys
                ]
                spent_values = [
                    records[key]["spent"] for key in keys
                ]
                net_values = [
                    received_values[i] - spent_values[i]
                    for i in range(len(keys))
                ]

                width = 0.36

                axis.bar(
                    [p - width / 2 for p in positions],
                    received_values,
                    width=width,
                    label="Received",
                    color="#2f855a"
                )
                axis.bar(
                    [p + width / 2 for p in positions],
                    spent_values,
                    width=width,
                    label="Spent",
                    color="#c53030"
                )
                axis.plot(
                    positions,
                    net_values,
                    marker="o",
                    linewidth=1.8,
                    label="Net cash flow",
                    color="#2b6cb0"
                )

                axis.set_title(
                    title,
                    loc="left",
                    fontsize=10,
                    fontweight="bold"
                )
                axis.set_xticks(positions)
                axis.set_xticklabels(
                    keys,
                    rotation=35,
                    ha="right",
                    fontsize=8
                )
                axis.set_ylabel("KES")
                axis.grid(axis="y", alpha=0.2)
                axis.legend(loc="upper left", fontsize=8, ncol=3)

            draw_period(
                axes[0], daily_data, "DAILY CASH FLOW", 31
            )
            draw_period(
                axes[1], weekly_data, "WEEKLY CASH FLOW", 12
            )
            draw_period(
                axes[2], monthly_data, "MONTHLY CASH FLOW", 12
            )

            chart_status.config(
                text=f"Showing {included_count} dated cash-flow transactions."
            )

            figure.tight_layout(pad=2.2)
            chart_canvas.draw()

        def apply_date_filter():
            render_cash_flow_charts()

        ttk.Button(
            controls,
            text="Apply Filter",
            command=apply_date_filter
        ).pack(side="left", padx=8)

        tk.Label(
            chart_tab,
            text=(
                "Custom dates use YYYY-MM-DD. "
                "Net cash flow = received minus spent. "
                "Only genuine transaction dates are included."
            ),
            bg="white",
            fg="#627d98",
            font=("Segoe UI", 9, "italic")
        ).pack(anchor="w", pady=(6, 0))

        render_cash_flow_charts()

'''

start = source.index(start_anchor)
end = source.index(end_anchor, start)

updated = source[:start] + chart_code + source[end:]

try:
    target.write_text(updated, encoding="utf-8")
    py_compile.compile(str(target), doraise=True)
except Exception:
    shutil.copy2(backup, target)
    raise

print("Interactive date filters installed successfully.")
print(f"Safety backup: {backup}")
print("Python syntax check: PASSED")
