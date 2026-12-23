from pathlib import Path
import sqlite3

from fastapi import FastAPI, HTTPException, Query
from .auth_routes import router as auth_router
from .transaction_routes import router as cloud_transactions_router

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "test_data" / "mpesa_test.db"

app = FastAPI(
    title="M-PESA Analytics Pro API",
    description="Development API for M-PESA Analytics Pro",
    version="1.0.0"
)

app.include_router(auth_router)
app.include_router(cloud_transactions_router)

INCOMING = {"RECEIVED", "DEPOSIT"}
OUTGOING = {
    "SENT", "WITHDRAWAL", "PAYBILL",
    "BUY_GOODS", "AIRTIME"
}


def connect():
    if not DB_PATH.exists():
        raise HTTPException(
            status_code=503,
            detail="Test database is unavailable."
        )

    con = sqlite3.connect(
        f"file:{DB_PATH.as_posix()}?mode=ro",
        uri=True,
        timeout=10
    )
    con.row_factory = sqlite3.Row
    return con


@app.get("/")
def root():
    return {
        "application": "M-PESA Analytics Pro",
        "api_version": "1.0.0",
        "status": "running",
        "documentation": "/docs"
    }


@app.get("/health")
def health():
    try:
        with connect() as con:
            con.execute("SELECT 1")
            count = con.execute(
                "SELECT COUNT(*) FROM transactions"
            ).fetchone()[0]

        return {
            "status": "healthy",
            "database": "connected",
            "transactions": count
        }

    except sqlite3.Error:
        raise HTTPException(
            status_code=503,
            detail="Database health check failed."
        )


@app.get("/transactions")
def transactions(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    transaction_type: str | None = None,
    search: str | None = Query(default=None, max_length=100)
):
    try:
        sql = """
            SELECT id, transaction_code, amount,
                   phone_number, recipient, transaction_date,
                   created_at, transaction_type,
                   transaction_cost, account_balance
            FROM transactions
        """
        conditions = []
        parameters = []

        if transaction_type:
            conditions.append("UPPER(transaction_type) = ?")
            parameters.append(transaction_type.strip().upper())

        if search:
            conditions.append("""
                (
                    transaction_code LIKE ?
                    OR recipient LIKE ?
                    OR phone_number LIKE ?
                )
            """)
            pattern = f"%{search.strip()}%"
            parameters.extend([pattern, pattern, pattern])

        if conditions:
            sql += " WHERE " + " AND ".join(conditions)

        count_sql = "SELECT COUNT(*) FROM transactions"
        if conditions:
            count_sql += " WHERE " + " AND ".join(conditions)

        filter_parameters = list(parameters)

        sql += " ORDER BY id DESC LIMIT ? OFFSET ?"
        parameters.extend([limit, offset])

        with connect() as con:
            rows = con.execute(sql, parameters).fetchall()
            total = con.execute(
                count_sql, filter_parameters
            ).fetchone()[0]

        return {
            "total_records": total,
            "limit": limit,
            "offset": offset,
            "returned": len(rows),
            "transactions": [dict(row) for row in rows]
        }

    except sqlite3.Error:
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve transactions."
        )


@app.get("/dashboard")
def dashboard():
    try:
        with connect() as con:
            rows = con.execute("""
                SELECT amount, transaction_type,
                       transaction_cost, account_balance
                FROM transactions
                ORDER BY id
            """).fetchall()

        totals = {}
        counts = {}
        total_value = 0.0
        costs = 0.0
        received = 0.0
        spent = 0.0
        latest_balance = None

        for row in rows:
            category = (
                row["transaction_type"] or "UNCLASSIFIED"
            ).upper()

            amount = float(row["amount"] or 0)
            cost = float(row["transaction_cost"] or 0)

            totals[category] = totals.get(category, 0.0) + amount
            counts[category] = counts.get(category, 0) + 1

            total_value += amount
            costs += cost

            if category in INCOMING:
                received += amount
            elif category in OUTGOING:
                spent += amount

            if row["account_balance"] is not None:
                latest_balance = float(row["account_balance"])

        return {
            "total_transactions": len(rows),
            "total_transaction_value": round(total_value, 2),
            "money_received": round(received, 2),
            "money_spent": round(spent, 2),
            "net_cash_flow": round(received - spent, 2),
            "transaction_costs": round(costs, 2),
            "latest_recorded_balance": latest_balance,
            "category_totals": totals,
            "category_counts": counts
        }

    except sqlite3.Error:
        raise HTTPException(
            status_code=500,
            detail="Could not calculate dashboard."
        )


