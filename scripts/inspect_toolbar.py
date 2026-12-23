from pathlib import Path

lines = Path("app/desktop_app.py").read_text(encoding="utf-8").splitlines()

for i in range(190, 212):
    print(f"{i+1}: {lines[i]}")
