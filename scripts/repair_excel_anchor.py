from pathlib import Path

p = Path("scripts/upgrade_excel_export.py")
source = p.read_text(encoding="utf-8")

old = '''button_anchor = \\'\\'\\'        ttk.Button(toolbar, text="Export PDF",
                    command=self.export_pdf_report).pack(side="left", padx=4)
\\'\\'\\'
'''

new = '''button_anchor = \\'\\'\\'        ttk.Button(toolbar, text="Export PDF",
                    command=self.export_pdf_report).pack(side="left", padx=4)
\\'\\'\\'
'''

if old not in source:
    print("Installer anchor declaration differs. No changes made.")
else:
    source = source.replace(old, new, 1)
    p.write_text(source, encoding="utf-8")
    print("Installer inspected.")
