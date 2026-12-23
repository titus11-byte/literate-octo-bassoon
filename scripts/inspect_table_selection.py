from pathlib import Path

lines = Path("app/desktop_app.py").read_text(encoding="utf-8").splitlines()

for start, end, title in [
    (108, 318, "INTERFACE AND TABLE"),
    (472, 545, "REFRESH AND TABLE ROWS")
]:
    print(f"\n========== {title} ==========")
    for n in range(start, min(end, len(lines)) + 1):
        print(f"{n}: {lines[n - 1]}")
