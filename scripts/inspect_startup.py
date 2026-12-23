from pathlib import Path

lines = Path("app/desktop_app.py").read_text(encoding="utf-8").splitlines()

for i, line in enumerate(lines):
    if "def __init__" in line or "class " in line:
        start = max(0, i - 3)
        end = min(len(lines), i + 55)

        print(f"\n--- Lines {start + 1}-{end} ---")
        for n in range(start, end):
            print(f"{n + 1}: {lines[n]}")
