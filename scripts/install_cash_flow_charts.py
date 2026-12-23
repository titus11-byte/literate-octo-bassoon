from pathlib import Path
from datetime import datetime
import shutil
import py_compile

target = Path("app/desktop_app.py")
source = target.read_text(encoding="utf-8")

if "chart_tab = tk.Frame(notebook" in source:
    raise SystemExit("Cash Flow Charts already appears to be installed.")

frame_anchor = '        category_tab = tk.Frame(notebook, bg="white", padx=12, pady=12)\n'
tab_anchor = '        notebook.add(category_tab, text="Categories & Data Quality")\n'
method_anchor = '    def show_financial_charts(self):\n'

for anchor in (frame_anchor, tab_anchor, method_anchor):
    if source.count(anchor) != 1:
        raise SystemExit(f"Expected one matching insertion point; found {source.count(anchor)}: {anchor.strip()}")

backup = target.with_name(
    f"desktop_app_before_cash_flow_charts_{datetime.now():%Y%m%d_%H%M%S}.py"
)
shutil.copy2(target, backup)

try:
    source = source.replace(
        frame_anchor,
        frame_anchor + '        chart_tab = tk.Frame(notebook, bg="white", padx=12, pady=12)\n',
        1
    )

    source = source.replace(
        tab_anchor,
        tab_anchor + '        notebook.add(chart_tab, text="Cash Flow Charts")\n',
        1
    )

    chart_code = '''        # Cash-flow charts use genuine transaction dates only.
        if valid_dates == 0:
            tk.Label(
                chart_tab,
                text=(
                    "Cash-flow charts will appear when valid transaction dates "
                    "are available. Import or creation timestamps are not used "
                    "as transaction dates."
                ),
                bg="white",
                fg="#627d98",
                font=("Segoe UI", 11),
                wraplength=750,
                justify="left"
            ).pack(anchor="w", padx=16, pady=20)
        else:
            figure = Figure(figsize=(10, 7.2), dpi=85)
            axes = [
                figure.add_subplot(311),
                figure.add_subplot(312),
                figure.add_subplot(313)
            ]

            def draw_cash_flow_period(axis, records, title, limit):
                keys = sorted(records.keys())[-limit:]
                positions = list(range(len(keys)))
                received_values = [records[key]["received"] for key in keys]
                spent_values = [records[key]["spent"] for key in keys]
                net_values = [
                    received_values[i] - spent_values[i]
                    for i in range(len(keys))
                ]

                width = 0.36
                axis.bar(
                    [position - width / 2 for position in positions],
                    received_values,
                    width=width,
                    label="Received",
                    color="#2f855a"
                )
                axis.bar(
                    [position + width / 2 for position in positions],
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

                axis.set_title(title, loc="left", fontsize=10, fontweight="bold")
                axis.set_xticks(positions)
                axis.set_xticklabels(keys, rotation=35, ha="right", fontsize=8)
                axis.set_ylabel("KES")
                axis.grid(axis="y", alpha=0.2)
                axis.legend(loc="upper left", fontsize=8, ncol=3)

            draw_cash_flow_period(
                axes[0], daily, "DAILY CASH FLOW — LAST 14 DAYS", 14
            )
            draw_cash_flow_period(
                axes[1], weekly, "WEEKLY CASH FLOW — LAST 12 WEEKS", 12
            )
            draw_cash_flow_period(
                axes[2], monthly, "MONTHLY CASH FLOW — LAST 12 MONTHS", 12
            )

            figure.tight_layout(pad=2.2)
            chart_canvas = FigureCanvasTkAgg(figure, master=chart_tab)
            chart_canvas.draw()
            chart_canvas.get_tk_widget().pack(fill="both", expand=True)

        tk.Label(
            chart_tab,
            text="Net cash flow = money received minus money spent.",
            bg="white",
            fg="#627d98",
            font=("Segoe UI", 9, "italic")
        ).pack(anchor="w", pady=(8, 0))


'''

    source = source.replace(method_anchor, chart_code + method_anchor, 1)
    target.write_text(source, encoding="utf-8")

    py_compile.compile(str(target), doraise=True)

except Exception:
    shutil.copy2(backup, target)
    raise

print("Cash Flow Charts installed successfully.")
print(f"Safety backup: {backup}")
print("Python syntax check: PASSED")
