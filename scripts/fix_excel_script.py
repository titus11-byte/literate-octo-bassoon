from pathlib import Path

p = Path("scripts/upgrade_excel_export.py")
lines = p.read_text(encoding="utf-8-sig").splitlines()

while lines and not lines[-1].strip():
    lines.pop()

while lines and lines[-1].strip() in ("'''", '"""'):
    lines.pop()

p.write_text("\n".join(lines) + "\n", encoding="utf-8")

print("Excel installer ending repaired.")
print("Final lines:")
for line in lines[-5:]:
    print(line)
