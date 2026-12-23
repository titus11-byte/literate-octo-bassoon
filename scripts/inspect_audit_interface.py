from pathlib import Path

p = Path("app/desktop_app.py")
lines = p.read_text(encoding="utf-8").splitlines()

terms = [
    "Professional Financial Dashboard",
    "Backup Database",
    "def show_transaction_details",
    "def edit_transaction",
    "def delete_transaction",
    "transaction_audit",
]

for term in terms:
    print(f"\n{'=' * 65}\n{term}\n{'=' * 65}")
    matches = [i for i, line in enumerate(lines) if term in line]
    if not matches:
        print("Not found")
        continue
    for i in matches:
        start = max(0, i - 5)
        end = min(len(lines), i + 12)
        for n in range(start, end):
            print(f"{n + 1}: {lines[n]}")
