import sqlite3
import re
import hashlib
import argparse
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "database" / "mpesa.db"


def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def initialize():
    with connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_code TEXT,
                amount REAL,
                phone_number TEXT,
                recipient TEXT,
                transaction_date TEXT,
                message TEXT NOT NULL,
                message_hash TEXT UNIQUE NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
    print("M-Pesa database initialized successfully.")


def extract_transaction_date(message):
    patterns = [
        r'\b\d{4}-\d{1,2}-\d{1,2}(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?\b',
        r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}(?:\s+(?:at\s*)?\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM)?)?\b',
        r'\b\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}(?:\s+(?:at\s*)?\d{1,2}:\d{2}\s*(?:AM|PM)?)?\b',
        r'\b\d{1,2}-[A-Za-z]{3,9}-\d{4}\b'
    ]

    formats = [
        "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
        "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y",
        "%d/%m/%y %H:%M", "%d/%m/%y",
        "%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M", "%d-%m-%Y",
        "%d-%m-%y %H:%M", "%d-%m-%y",
        "%d/%m/%Y at %I:%M %p", "%d/%m/%y at %I:%M %p",
        "%d-%m-%Y at %I:%M %p", "%d-%m-%y at %I:%M %p",
        "%d %B %Y", "%d %b %Y",
        "%d %B %Y at %I:%M %p", "%d %b %Y at %I:%M %p",
        "%d %b %Y %H:%M", "%d %B %Y %H:%M",
        "%d/%m/%Y at %H:%M", "%d/%m/%y at %H:%M",
        "%d-%m-%Y at %H:%M", "%d-%m-%y at %H:%M",
        "%d-%b-%Y", "%d-%B-%Y"
    ]

    for pattern in patterns:
        match = re.search(pattern, message, re.IGNORECASE)
        if not match:
            continue

        value = match.group(0).strip()

        for fmt in formats:
            try:
                return datetime.strptime(value, fmt).isoformat(sep=" ")
            except ValueError:
                continue

    return None


def extract_contact(message):
    phone_pattern = r'(?<!\w)(?:\+?254|0)(?:7|1)\d{8}(?!\w)'
    phone_match = re.search(phone_pattern, message)
    phone = phone_match.group(0) if phone_match else None

    patterns = [
        (r'\bsent\s+to\s+(.+)', "SENT"),
        (r'\bpaid\s+to\s+(.+)', "SENT"),
        (r'\breceived\s+from\s+(.+)', "RECEIVED"),
        (r'\bfrom\s+(.+)', "RECEIVED")
    ]

    person = None
    kind = "UNCLASSIFIED"

    for pattern, transaction_type in patterns:
        match = re.search(pattern, message, re.IGNORECASE)

        if match:
            person = match.group(1).strip()

            person = re.split(
                r'\s+(?:on\s+\d|at\s+\d|via\s+PayBill|via\s+Buy\s+Goods|New\s+M-PESA|Account|Balance|Transaction\s+cost)\b',
                person,
                maxsplit=1,
                flags=re.IGNORECASE
            )[0]

            person = person.strip(" .,:;-")
            kind = transaction_type
            break

    if person and phone:
        person = person.replace(phone, "").strip(" .,:;-")

    if person:
        person = re.sub(r'\s+', ' ', person).strip()

    return {
        "phone": phone,
        "recipient": person or None,
        "type": kind
    }
def extract(message):
    code_match = re.search(r'\b[A-Z0-9]{8,12}\b', message)

    amount_match = re.search(
        r'(?:Kshs?|KES)\s*([\d,]+(?:\.\d{1,2})?)',
        message,
        re.IGNORECASE
    )

    contact = extract_contact(message)

    cost_match = re.search(
        r'(?:Transaction\s+cost|Cost)\s*[:,]?\s*(?:Kshs?|KES)\s*([\d,]+(?:\.\d{1,2})?)',
        message,
        re.IGNORECASE
    )

    balance_match = re.search(
        r'(?:New\s+)?M-PESA\s+balance\s*(?:is|of)?\s*[:,]?\s*(?:Kshs?|KES)\s*([\d,]+(?:\.\d{1,2})?)',
        message,
        re.IGNORECASE
    )

    text = message.lower()
    transaction_type = contact["type"]

    if re.search(r'\b(withdraw|withdrawal|cash out)\b', text):
        transaction_type = "WITHDRAWAL"
    elif re.search(r'\b(deposit|cash deposit)\b', text):
        transaction_type = "DEPOSIT"
    elif re.search(r'\b(paybill|pay bill)\b', text):
        transaction_type = "PAYBILL"
    elif re.search(r'\b(buy goods|till number|merchant payment)\b', text):
        transaction_type = "BUY_GOODS"
    elif re.search(r'\b(bought airtime|airtime purchase)\b', text):
        transaction_type = "AIRTIME"
    elif re.search(r'\bsent\s+to\b|\bpaid\s+to\b', text):
        transaction_type = "SENT"
    elif re.search(r'\breceived\s+from\b', text):
        transaction_type = "RECEIVED"

    return {
        "code": code_match.group(0) if code_match else None,
        "amount": float(amount_match.group(1).replace(",", "")) if amount_match else None,
        "date": extract_transaction_date(message),
        "phone": contact["phone"],
        "recipient": contact["recipient"],
        "type": transaction_type,
        "cost": float(cost_match.group(1).replace(",", "")) if cost_match else None,
        "balance": float(balance_match.group(1).replace(",", "")) if balance_match else None
    }
def save_message(message):
    message = message.strip()

    if not message:
        raise ValueError("Message cannot be empty.")

    digest = hashlib.sha256(message.encode("utf-8")).hexdigest()
    details = extract(message)

    with connect() as con:
        con.execute("""
            INSERT INTO transactions
            (transaction_code, amount, phone_number, recipient,
             transaction_date, message, message_hash, created_at,
             transaction_type, transaction_cost, account_balance)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            details["code"],
            details["amount"],
            details["phone"],
            details["recipient"],
            details["date"],
            message,
            digest,
            datetime.now(timezone.utc).isoformat(),
            details["type"],
            details["cost"],
            details["balance"]
        ))

    return details


def backfill_contacts():
    updated = 0

    with connect() as con:
        rows = con.execute("""
            SELECT id, message FROM transactions
        """).fetchall()

        for row in rows:
            details = extract(row["message"])

            con.execute("""
                UPDATE transactions
                SET phone_number = COALESCE(NULLIF(phone_number, ''), ?),
                    recipient = COALESCE(NULLIF(recipient, ''), ?),
                    transaction_date = COALESCE(NULLIF(transaction_date, ''), ?),
                    transaction_type = CASE
                        WHEN transaction_type IS NULL
                             OR transaction_type = ''
                             OR transaction_type = 'UNCLASSIFIED'
                        THEN CASE
                            WHEN ? != 'UNCLASSIFIED' THEN ?
                            ELSE transaction_type
                        END
                        ELSE transaction_type
                    END,
                    transaction_cost = COALESCE(transaction_cost, ?),
                    account_balance = COALESCE(account_balance, ?)
                WHERE id = ?
            """, (
                details["phone"],
                details["recipient"],
                details["date"],
                details["type"],
                details["type"],
                details["cost"],
                details["balance"],
                row["id"]
            ))

            updated += 1

    print("Existing transactions checked:", updated)
    print("Transaction details upgrade completed.")


def add_message(message):
    try:
        details = save_message(message)
    except sqlite3.IntegrityError:
        print("This exact SMS has already been archived.")
        return

    print("Message archived successfully.")
    print("Reference:", details["code"] or "Not detected")
    print("Amount:", details["amount"] if details["amount"] is not None else "Not detected")
    print("Type:", details["type"])
    print("Contact:", details["recipient"] or "Not detected")
    print("Phone:", details["phone"] or "Not detected")
    print("Transaction date:", details["date"] or "Not detected")


def show_transactions():
    with connect() as con:
        rows = con.execute("""
            SELECT id, transaction_code, amount, phone_number,
                   recipient, transaction_date, created_at
            FROM transactions ORDER BY id DESC
        """).fetchall()

    if not rows:
        print("No archived transactions yet.")
        return

    for row in rows:
        print(dict(row))


def search_transactions(term):
    with connect() as con:
        rows = con.execute("""
            SELECT * FROM transactions
            WHERE message LIKE ? OR transaction_code LIKE ?
            OR recipient LIKE ? OR phone_number LIKE ?
            ORDER BY id DESC
        """, (
            f"%{term}%", f"%{term}%",
            f"%{term}%", f"%{term}%"
        )).fetchall()

    for row in rows:
        print(dict(row))


def import_messages(file_path):
    path = Path(file_path)

    if not path.exists():
        print("Import file not found:", path)
        return

    imported = 0
    duplicates = 0
    empty = 0
    dates_found = 0

    messages = path.read_text(encoding="utf-8-sig").splitlines()

    for message in messages:
        message = message.strip()

        if not message:
            empty += 1
            continue

        try:
            details = save_message(message)
            imported += 1
            if details["date"]:
                dates_found += 1
        except sqlite3.IntegrityError:
            duplicates += 1

    print("Bulk import completed.")
    print("Imported:", imported)
    print("Duplicates skipped:", duplicates)
    print("Empty lines skipped:", empty)
    print("Dates detected:", dates_found)


def main():
    parser = argparse.ArgumentParser(description="M-Pesa Archive Engine")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init")
    sub.add_parser("backfill")

    add = sub.add_parser("add")
    add.add_argument("--message", required=True)

    sub.add_parser("list")

    bulk = sub.add_parser("import")
    bulk.add_argument("file")

    search = sub.add_parser("search")
    search.add_argument("term")

    args = parser.parse_args()

    if args.command == "init":
        initialize()
    elif args.command == "backfill":
        backfill_contacts()
    elif args.command == "add":
        add_message(args.message)
    elif args.command == "import":
        import_messages(args.file)
    elif args.command == "list":
        show_transactions()
    elif args.command == "search":
        search_transactions(args.term)


if __name__ == "__main__":
    main()


