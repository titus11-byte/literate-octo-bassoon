from pathlib import Path

source = Path("app/desktop_app.py").read_text(encoding="utf-8")
lines = source.splitlines()

sections = [
    ("IMPORTS", 1, 75),
    ("INITIALIZATION", 77, 108),
    ("DATABASE LOADING", 452, 472),
    ("TRANSACTION DETAILS", 1145, 1248)
]

for title, start, end in sections:
    print(f"\n{'=' * 20} {title} {'=' * 20}")
    for number in range(start, min(end, len(lines)) + 1):
        print(f"{number}: {lines[number - 1]}")
