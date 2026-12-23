import os
import json
import sqlite3
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "database" / "mpesa.db"

def api(method, endpoint, token=None, data=None):
    base = os.getenv("MPESA_API_URL", "http://127.0.0.1:8000").rstrip("/")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(
        base + endpoint, data=body, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            result = response.read().decode()
            return json.loads(result) if result else None
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        if exc.code == 409:
            raise RuntimeError("HTTP 409: Already exists") from exc
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"API connection failed: {exc.reason}") from exc

def login(email, password):
    return api("POST", "/auth/login", data={
        "email": email, "password": password
    })

def get_cloud_transactions(token, limit=1000):
    return api("GET", f"/cloud/transactions?limit={limit}", token=token)

def local_transactions():
    if not DB.exists():
        raise FileNotFoundError(str(DB))
    with sqlite3.connect(DB) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute("""
            SELECT transaction_code, amount, phone_number, recipient,
                   transaction_date, message, message_hash,
                   transaction_type, transaction_cost, account_balance
            FROM transactions ORDER BY created_at
        """).fetchall()
        return [dict(row) for row in rows]

def sync_transactions(token):
    cloud = get_cloud_transactions(token)
    if isinstance(cloud, dict):
        cloud = cloud.get("transactions", cloud.get("data", []))
    if not isinstance(cloud, list):
        raise RuntimeError("Unexpected cloud transaction response.")

    downloaded = 0
    uploaded = 0
    already_on_cloud = 0
    failed = 0
    errors = []

    cloud_hashes = {
        str(row.get("message_hash"))
        for row in cloud
        if isinstance(row, dict) and row.get("message_hash")
    }

    columns = (
        "transaction_code", "amount", "phone_number", "recipient",
        "transaction_date", "message", "message_hash", "created_at",
        "transaction_type", "transaction_cost", "account_balance"
    )

    with sqlite3.connect(DB) as con:
        for row in cloud:
            if not isinstance(row, dict):
                continue
            values = [row.get(column) for column in columns]
            if not values[7]:
                values[7] = datetime.now(timezone.utc).isoformat()
            if not values[5] or not values[6]:
                continue
            cursor = con.execute(
                "INSERT OR IGNORE INTO transactions (" +
                ",".join(columns) + ") VALUES (" +
                ",".join("?" for _ in columns) + ")",
                values
            )
            downloaded += cursor.rowcount

    for record in local_transactions():
        message_hash = record.get("message_hash")
        if not message_hash:
            failed += 1
            errors.append("A local transaction has no message_hash.")
            continue
        key = str(message_hash)
        if key in cloud_hashes:
            already_on_cloud += 1
            continue
        payload = {k: v for k, v in record.items() if v is not None}
        try:
            api("POST", "/cloud/transactions", token=token, data=payload)
            uploaded += 1
            cloud_hashes.add(key)
        except RuntimeError as exc:
            if "HTTP 409" in str(exc):
                already_on_cloud += 1
                cloud_hashes.add(key)
            else:
                failed += 1
                errors.append(str(exc))

    return {
        "downloaded": downloaded,
        "uploaded": uploaded,
        "already_on_cloud": already_on_cloud,
        "failed": failed,
        "errors": errors[:10]
    }

def upload_local_transactions(token):
    result = sync_transactions(token)
    result["total"] = result["uploaded"] + result["already_on_cloud"] + result["failed"]
    return result
