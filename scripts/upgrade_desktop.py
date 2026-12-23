from pathlib import Path

p = Path("app/desktop_app.py")
s = p.read_text(encoding="utf-8-sig")

old = '''def classify(message):
    msg = message.lower()

    if "received from" in msg or "you have received" in msg or "received ksh" in msg:
        return "RECEIVED"

    if "sent to" in msg or "you sent" in msg or "paid to" in msg:
        return "SENT"

    return "UNCLASSIFIED"
'''

new = '''def classify(message, stored_type=None):
    valid_types = {
        "RECEIVED", "SENT", "WITHDRAWAL", "DEPOSIT",
        "PAYBILL", "BUY_GOODS", "AIRTIME", "UNCLASSIFIED"
    }

    if stored_type:
        kind = str(stored_type).strip().upper()
        if kind in valid_types:
            return kind

    msg = (message or "").lower()

    if "withdraw" in msg:
        return "WITHDRAWAL"
    if "deposit" in msg:
        return "DEPOSIT"
    if "paybill" in msg:
        return "PAYBILL"
    if "buy goods" in msg or "till number" in msg:
        return "BUY_GOODS"
    if "airtime" in msg:
        return "AIRTIME"
    if "received from" in msg or "you have received" in msg or "received ksh" in msg:
        return "RECEIVED"
    if "sent to" in msg or "you sent" in msg:
        return "SENT"

    return "UNCLASSIFIED"
'''

if old not in s:
    raise SystemExit("STOP: Original classify function not found. No changes applied.")

s = s.replace(old, new, 1)

s = s.replace(
    "recipient, transaction_date, created_at, message",
    "recipient, transaction_date, created_at, message,\\n                       transaction_type, transaction_cost, account_balance",
    1
)

s = s.replace(
    'classify(item["message"])',
    'classify(item["message"], item.get("transaction_type"))'
)

old_dashboard = '''            if kind == "RECEIVED":
                received += amount
            elif kind == "SENT":
                sent += amount
'''
new_dashboard = '''            if kind in ("RECEIVED", "DEPOSIT"):
                received += amount
            elif kind in ("SENT", "WITHDRAWAL", "PAYBILL", "BUY_GOODS", "AIRTIME"):
                sent += amount
'''

if old_dashboard not in s:
    raise SystemExit("STOP: Dashboard calculation block not found. No changes applied.")

s = s.replace(old_dashboard, new_dashboard, 1)

p.write_text(s, encoding="utf-8")
print("Desktop classification upgrade applied.")
