from pathlib import Path
import sqlite3
import shutil

app_path = Path("app/desktop_app.py")
db_path = Path("database/mpesa.db")
source = app_path.read_text(encoding="utf-8")

backup_code = Path("app/desktop_app_before_transaction_management.py")
shutil.copy2(app_path, backup_code)

backup_dir = Path("database/backups")
backup_dir.mkdir(parents=True, exist_ok=True)

# Back up the live database before creating the audit table.
from datetime import datetime
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
db_backup = backup_dir / f"before_transaction_management_{stamp}.db"

with sqlite3.connect(db_path) as original:
    with sqlite3.connect(db_backup) as destination:
        original.backup(destination)

# Create an independent audit table. Existing transactions are untouched.
with sqlite3.connect(db_path) as connection:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS transaction_audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            changed_at TEXT NOT NULL,
            old_data TEXT,
            new_data TEXT
        )
    """)
    connection.commit()

# Add JSON support.
if "import json" not in source:
    source = source.replace(
        "import sqlite3",
        "import sqlite3\nimport json",
        1
    )

# Give each Treeview row its actual database ID.
old_insert = '''            self.table.insert(
                "", "end",
                values=(
                    reference,
                    kind,
                    f"{amount:,.2f}",
                    person,
                    date
                ),
                tags=(kind,)
            )'''

new_insert = '''            self.table.insert(
                "", "end",
                iid=str(item["id"]),
                values=(
                    reference,
                    kind,
                    f"{amount:,.2f}",
                    person,
                    date
                ),
                tags=(kind,)
            )'''

if old_insert in source:
    source = source.replace(old_insert, new_insert, 1)
elif 'iid=str(item["id"])' not in source:
    raise SystemExit("Could not locate the transaction table insertion code.")

# Make details lookup use the database ID, not the reference.
old_lookup = '''        reference = values[0]

        item = next(
            (record for record in self.transactions
             if (record.get("transaction_code") or "N/A") == reference),
            None
        )'''

new_lookup = '''        try:
            record_id = int(selected[0])
        except (ValueError, TypeError):
            return

        item = next(
            (record for record in self.transactions
             if int(record.get("id")) == record_id),
            None
        )

        if item is None:
            return

        reference = item.get("transaction_code") or "N/A"'''

if old_lookup in source:
    source = source.replace(old_lookup, new_lookup, 1)
elif "record_id = int(selected[0])" not in source:
    raise SystemExit("Could not locate the transaction details lookup.")

# Add the management buttons to the details window.
old_close = '''        ttk.Button(
            window,
            text="Close",
            command=window.destroy
        ).pack(pady=(0, 15))'''

new_close = '''        actions = tk.Frame(window, bg="#f3f6fb")
        actions.pack(fill="x", padx=20, pady=(0, 15))

        ttk.Button(
            actions,
            text="Edit Transaction",
            command=lambda: self.edit_transaction(item, window)
        ).pack(side="left", padx=5)

        ttk.Button(
            actions,
            text="Delete Transaction",
            command=lambda: self.delete_transaction(item, window)
        ).pack(side="left", padx=5)

        ttk.Button(
            actions,
            text="Close",
            command=window.destroy
        ).pack(side="right", padx=5)'''

if old_close in source:
    source = source.replace(old_close, new_close, 1)
elif "text=\"Edit Transaction\"" not in source:
    raise SystemExit("Could not locate the transaction details Close button.")

methods = r'''

    def _create_safety_backup(self):
        backup_dir = ROOT / "database" / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        destination = backup_dir / f"before_change_{stamp}.db"

        with sqlite3.connect(DB) as original:
            with sqlite3.connect(destination) as backup:
                original.backup(backup)

        return destination

    def edit_transaction(self, item, details_window=None):
        record_id = int(item["id"])

        dialog = tk.Toplevel(self.root)
        dialog.title("Edit Transaction")
        dialog.geometry("560x650")
        dialog.minsize(480, 580)
        dialog.configure(bg="#f3f6fb")
        dialog.transient(self.root)
        dialog.grab_set()

        tk.Label(
            dialog,
            text="EDIT TRANSACTION",
            font=("Segoe UI", 18, "bold"),
            bg="#102a43",
            fg="white",
            pady=16
        ).pack(fill="x")

        form = tk.Frame(dialog, bg="white")
        form.pack(fill="both", expand=True, padx=20, pady=20)

        fields = [
            ("Amount (KES)", "amount"),
            ("Phone number", "phone_number"),
            ("Recipient / Sender", "recipient"),
            ("Transaction date", "transaction_date"),
            ("Transaction cost (KES)", "transaction_cost"),
            ("Account balance (KES)", "account_balance")
        ]

        variables = {}

        for label, key in fields:
            tk.Label(
                form,
                text=label,
                bg="white",
                fg="#334155",
                font=("Segoe UI", 9, "bold")
            ).pack(anchor="w", padx=15, pady=(10, 3))

            variable = tk.StringVar(
                value="" if item.get(key) is None else str(item.get(key))
            )
            variables[key] = variable

            tk.Entry(
                form,
                textvariable=variable,
                font=("Segoe UI", 10),
                relief="solid",
                bd=1
            ).pack(fill="x", padx=15, ipady=6)

        tk.Label(
            form,
            text="Transaction category",
            bg="white",
            fg="#334155",
            font=("Segoe UI", 9, "bold")
        ).pack(anchor="w", padx=15, pady=(12, 3))

        type_var = tk.StringVar(
            value=classify(item.get("message"), item.get("transaction_type"))
        )

        ttk.Combobox(
            form,
            textvariable=type_var,
            values=[
                "RECEIVED", "SENT", "WITHDRAWAL", "DEPOSIT",
                "PAYBILL", "BUY_GOODS", "AIRTIME", "UNCLASSIFIED"
            ],
            state="readonly"
        ).pack(fill="x", padx=15)

        tk.Label(
            form,
            text="Original SMS and reference are protected.",
            bg="white",
            fg="#64748b",
            font=("Segoe UI", 9)
        ).pack(anchor="w", padx=15, pady=12)

        def save_changes():
            try:
                amount = float(variables["amount"].get().strip())
                if amount < 0:
                    raise ValueError("Amount cannot be negative.")

                optional_numbers = {}
                for key in ("transaction_cost", "account_balance"):
                    raw = variables[key].get().strip()
                    optional_numbers[key] = (
                        None if not raw else float(raw)
                    )
                    if optional_numbers[key] is not None and optional_numbers[key] < 0:
                        raise ValueError(f"{key.replace('_', ' ').title()} cannot be negative.")

                category = type_var.get().strip().upper()
                allowed = {
                    "RECEIVED", "SENT", "WITHDRAWAL", "DEPOSIT",
                    "PAYBILL", "BUY_GOODS", "AIRTIME", "UNCLASSIFIED"
                }
                if category not in allowed:
                    raise ValueError("Select a valid transaction category.")

                date_value = variables["transaction_date"].get().strip() or None

                changes = {
                    "amount": amount,
                    "phone_number": variables["phone_number"].get().strip() or None,
                    "recipient": variables["recipient"].get().strip() or None,
                    "transaction_date": date_value,
                    "transaction_type": category,
                    "transaction_cost": optional_numbers["transaction_cost"],
                    "account_balance": optional_numbers["account_balance"]
                }

                self._create_safety_backup()

                connection = sqlite3.connect(DB)
                connection.row_factory = sqlite3.Row

                try:
                    connection.execute("BEGIN IMMEDIATE")

                    old_row = connection.execute(
                        "SELECT * FROM transactions WHERE id = ?",
                        (record_id,)
                    ).fetchone()

                    if old_row is None:
                        raise ValueError("This transaction no longer exists.")

                    old_data = dict(old_row)

                    connection.execute("""
                        UPDATE transactions
                        SET amount = ?,
                            phone_number = ?,
                            recipient = ?,
                            transaction_date = ?,
                            transaction_type = ?,
                            transaction_cost = ?,
                            account_balance = ?
                        WHERE id = ?
                    """, (
                        changes["amount"],
                        changes["phone_number"],
                        changes["recipient"],
                        changes["transaction_date"],
                        changes["transaction_type"],
                        changes["transaction_cost"],
                        changes["account_balance"],
                        record_id
                    ))

                    new_row = connection.execute(
                        "SELECT * FROM transactions WHERE id = ?",
                        (record_id,)
                    ).fetchone()

                    connection.execute("""
                        INSERT INTO transaction_audit
                        (transaction_id, action, changed_at, old_data, new_data)
                        VALUES (?, 'EDIT', ?, ?, ?)
                    """, (
                        record_id,
                        datetime.now().astimezone().isoformat(),
                        json.dumps(old_data, default=str),
                        json.dumps(dict(new_row), default=str)
                    ))

                    connection.commit()

                except Exception:
                    connection.rollback()
                    raise
                finally:
                    connection.close()

                dialog.destroy()
                if details_window is not None:
                    details_window.destroy()

                self.refresh()
                messagebox.showinfo(
                    "Transaction Updated",
                    "Transaction updated successfully.\n"
                    "A backup and audit-history entry were created."
                )

            except ValueError as error:
                messagebox.showerror("Invalid Information", str(error))
            except Exception as error:
                messagebox.showerror("Update Failed", str(error))

        buttons = tk.Frame(dialog, bg="#f3f6fb")
        buttons.pack(fill="x", padx=20, pady=(0, 15))

        ttk.Button(
            buttons,
            text="Save Changes",
            command=save_changes
        ).pack(side="left", padx=5)

        ttk.Button(
            buttons,
            text="Cancel",
            command=dialog.destroy
        ).pack(side="right", padx=5)

    def delete_transaction(self, item, details_window=None):
        record_id = int(item["id"])
        reference = item.get("transaction_code") or "N/A"

        confirmed = messagebox.askyesno(
            "Confirm Transaction Deletion",
            f"Delete transaction {reference}?\n\n"
            "A database backup and audit record will be created.\n"
            "This action cannot be undone from the application.",
            icon="warning"
        )

        if not confirmed:
            return

        try:
            self._create_safety_backup()

            connection = sqlite3.connect(DB)
            connection.row_factory = sqlite3.Row

            try:
                connection.execute("BEGIN IMMEDIATE")

                old_row = connection.execute(
                    "SELECT * FROM transactions WHERE id = ?",
                    (record_id,)
                ).fetchone()

                if old_row is None:
                    raise ValueError("This transaction no longer exists.")

                connection.execute("""
                    INSERT INTO transaction_audit
                    (transaction_id, action, changed_at, old_data, new_data)
                    VALUES (?, 'DELETE', ?, ?, NULL)
                """, (
                    record_id,
                    datetime.now().astimezone().isoformat(),
                    json.dumps(dict(old_row), default=str)
                ))

                connection.execute(
                    "DELETE FROM transactions WHERE id = ?",
                    (record_id,)
                )

                connection.commit()

            except Exception:
                connection.rollback()
                raise
            finally:
                connection.close()

            if details_window is not None:
                details_window.destroy()

            self.refresh()

            messagebox.showinfo(
                "Transaction Deleted",
                "Transaction deleted successfully.\n"
                "Its previous details remain in the audit history."
            )

        except Exception as error:
            messagebox.showerror("Deletion Failed", str(error))

'''

if "def edit_transaction(self, item, details_window=None):" not in source:
    marker = "    def show_transaction_details(self, event=None):"
    if marker not in source:
        raise SystemExit("Could not find transaction details method.")
    source = source.replace(marker, methods + marker, 1)

app_path.write_text(source, encoding="utf-8")

print("Transaction management upgrade installed.")
print(f"Application backup: {backup_code}")
print(f"Database backup: {db_backup}")
print("Audit-history table created.")
