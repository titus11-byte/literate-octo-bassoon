from pathlib import Path

p = Path("app/desktop_app.py")
lines = p.read_text(encoding="utf-8").splitlines()

for i, line in enumerate(lines):
    if "Export PDF" in line or "export_pdf_report" in line:
        print(f"Line {i + 1}: {line!r}")
