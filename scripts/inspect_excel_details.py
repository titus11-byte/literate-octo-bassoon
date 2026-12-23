from pathlib import Path
import importlib.util

p = Path("app/desktop_app.py")
lines = p.read_text(encoding="utf-8").splitlines()

print("OPENPYXL:", "INSTALLED" if importlib.util.find_spec("openpyxl") else "NOT INSTALLED")

print("\n--- IMPORTS ---")
for i, line in enumerate(lines[:45], 1):
    print(f"{i}: {line}")

print("\n--- CSV EXPORT ---")
for i in range(2376, min(len(lines), 2455)):
    print(f"{i+1}: {lines[i]}")
