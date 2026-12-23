from pathlib import Path
import shutil

p = Path("app/desktop_app.py")
source = p.read_text(encoding="utf-8")

if "def export_excel(self):" in source:
    raise SystemExit("Excel export already installed.")

backup = Path("app/desktop_app_before_excel_export.py")
if not backup.exists():
    shutil.copy2(p, backup)

button = '        ttk.Button(toolbar, text="Export PDF",\n                    command=self.export_pdf_report).pack(side="left", padx=4)'

if button not in source:
    raise SystemExit("PDF button not found. No changes made.")

source = source.replace(
    button,
    button + '\n        ttk.Button(toolbar, text="Export Excel", command=self.export_excel).pack(side="left", padx=4)',
    1
)

p.write_text(source, encoding="utf-8")
print("Excel button added. Export method will be installed next.")
