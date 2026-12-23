from pathlib import Path

p = Path("app/desktop_app.py")
lines = p.read_text(encoding="utf-8").splitlines()

terms = [
    "def export_csv",
    "def export_pdf",
    "Export CSV",
    "Export PDF",
    "import openpyxl",
    "def show_advanced_analytics",
]

for term in terms:
    print(f"\n{'=' * 55}\n{term}\n{'=' * 55}")
    matches = [i for i, line in enumerate(lines) if term in line]
    if not matches:
        print("Not found")
    for i in matches:
        for n in range(max(0, i - 3), min(len(lines), i + 12)):
            print(f"{n + 1}: {lines[n]}")
