from pathlib import Path
import ast
import sqlite3

file = Path("app/desktop_app.py")
source = file.read_text(encoding="utf-8")
tree = ast.parse(source)

print("\n========== APPLICATION METHODS ==========")
for node in ast.walk(tree):
    if isinstance(node, ast.ClassDef):
        print(f"\nCLASS: {node.name}")
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                print(f"  {item.name} (line {item.lineno})")

print("\n========== TRANSACTION TABLE ==========")
db = sqlite3.connect("database/mpesa.db")
cursor = db.cursor()

cursor.execute("PRAGMA table_info(transactions)")
for row in cursor.fetchall():
    print(row)

print("\n========== DATABASE TABLES ==========")
cursor.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
)
for row in cursor.fetchall():
    print(row[0])

print("\n========== TRANSACTION COUNT ==========")
cursor.execute("SELECT COUNT(*) FROM transactions")
print(cursor.fetchone()[0])

db.close()

print("\n========== TRANSACTION UI REFERENCES ==========")
for number, line in enumerate(source.splitlines(), 1):
    if any(word in line.lower() for word in (
        "treeview", "show_transaction_details",
        "load_data", "transaction_code"
    )):
        print(f"{number}: {line.strip()}")

print("\nDiagnostic completed.")
