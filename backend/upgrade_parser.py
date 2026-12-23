
from pathlib import Path
import re

path = Path(__file__).with_name("mpesa_engine.py")
code = path.read_text(encoding="utf-8-sig")

new_function = r'''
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
'''

pattern = r'def extract\(message\):.*?(?=\ndef save_message\()'

updated, count = re.subn(
    pattern,
    lambda match: new_function.strip(),
    code,
    count=1,
    flags=re.DOTALL
)

if count != 1:
    raise SystemExit("Could not safely locate extract(). No changes made.")

path.write_text(updated, encoding="utf-8")
print("Parser extraction function upgraded.")
