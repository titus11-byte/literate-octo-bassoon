
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


try:
    from app.cloud_sync_ui import open_cloud_sync
except ImportError:
    from cloud_sync_ui import open_cloud_sync

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import os
import sqlite3
import json

import shutil
from tkinter import filedialog

import csv
from pathlib import Path
from datetime import datetime, timezone, timedelta

from io import BytesIO
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table,
    TableStyle, Image as PDFImage
)


if getattr(sys, "frozen", False):
    ROOT = Path.home() / "AppData" / "Local" / "M-PESA Analytics Pro"
else:
    ROOT = PROJECT_ROOT

DB = ROOT / "database" / "mpesa.db"
EAT = timezone(timedelta(hours=3))

def classify(message, stored_type=None):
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

def local_time(sms_date, created_at):
    value = sms_date or created_at

    if not value:
        return "Unknown"

    try:
        dt = datetime.fromisoformat(value)

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        return dt.astimezone(EAT).strftime("%d %b %Y, %I:%M %p")
    except (ValueError, TypeError):
        return str(value)

def initialize_database():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_code TEXT,
                amount REAL,
                phone_number TEXT,
                recipient TEXT,
                transaction_date TEXT,
                message TEXT NOT NULL,
                message_hash TEXT UNIQUE NOT NULL,
                created_at TEXT NOT NULL,
                transaction_type TEXT,
                transaction_cost REAL,
                account_balance REAL
            );

            CREATE TABLE IF NOT EXISTS transaction_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                changed_at TEXT NOT NULL,
                old_data TEXT,
                new_data TEXT
            );
        """)
        connection.commit()

class MpesaApp:
    def __init__(self, root):
        initialize_database()
        self.root = root
        self.root.title("M-PESA PERSONAL ANALYTICS")
        self.root.geometry("1250x760")
        self.root.minsize(950, 600)
        self.root.configure(bg="#f3f6fb")

        self.transactions = []
        self.setup_style()
        self.sort_column = None
        self.sort_reverse = False

        self.build_interface()
        self.refresh()
        self.create_daily_backup()

    def create_daily_backup(self):
        if not DB.exists():
            return

        backup_dir = ROOT / "database" / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)

        today = datetime.now().strftime("%Y%m%d")
        destination = backup_dir / f"mpesa_daily_backup_{today}.db"

        # Only one automatic backup per day.
        if destination.exists():
            return

        temporary = backup_dir / f".mpesa_daily_backup_{today}.tmp.db"

        try:
            if temporary.exists():
                temporary.unlink()

            original = sqlite3.connect(DB)
            backup = sqlite3.connect(temporary)

            try:
                original.backup(backup)
            finally:
                backup.close()
                original.close()

            check_connection = sqlite3.connect(temporary)
            try:
                integrity = check_connection.execute(
                    "PRAGMA integrity_check"
                ).fetchone()[0]
            finally:
                check_connection.close()

            if integrity != "ok":
                raise ValueError("Automatic backup integrity check failed.")

            temporary.replace(destination)

        except Exception as error:
            if temporary.exists():
                temporary.unlink()

            messagebox.showwarning(
                "Automatic Backup Warning",
                f"Daily backup could not be completed:\n{error}"
            )

    def setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Treeview",
            background="white",
            foreground="#172033",
            rowheight=35,
            fieldbackground="white",
            font=("Segoe UI", 10)
        )
        style.configure(
            "Treeview.Heading",
            background="#e8eef6",
            foreground="#172033",
            font=("Segoe UI", 10, "bold")
        )
        style.map("Treeview", background=[("selected", "#dbeafe")])

    def build_interface(self):
        header = tk.Frame(self.root, bg="#102a43", height=90)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header, text="M-PESA",
            font=("Segoe UI", 25, "bold"),
            fg="white", bg="#102a43"
        ).pack(side="left", padx=(25, 8), pady=18)

        tk.Label(
            header, text="PERSONAL ANALYTICS",
            font=("Segoe UI", 11, "bold"),
            fg="#a9d6e5", bg="#102a43"
        ).pack(side="left", pady=27)

        tk.Label(
            header, text="YOUR MONEY. YOUR RECORDS.",
            font=("Segoe UI", 9, "bold"),
            fg="white", bg="#102a43"
        ).pack(side="right", padx=25)

        body = tk.Frame(self.root, bg="#f3f6fb")
        body.pack(fill="both", expand=True, padx=22, pady=18)

        self.cards = tk.Frame(body, bg="#f3f6fb")
        self.cards.pack(fill="x", pady=(0, 18))

        self.card_values = {}
        card_data = [
            ("TOTAL RECEIVED", "received", "#087f5b"),
            ("TOTAL SENT", "sent", "#c2410c"),
            ("NET FLOW", "net", "#1d4ed8"),
            ("TRANSACTIONS", "count", "#6d28d9")
        ]

        for heading, key, color in card_data:
            card = tk.Frame(self.cards, bg="white", highlightbackground="#dce4ed", highlightthickness=1)
            card.pack(side="left", fill="both", expand=True, padx=5)

            tk.Label(
                card, text=heading, bg="white", fg="#64748b",
                font=("Segoe UI", 9, "bold")
            ).pack(anchor="w", padx=15, pady=(14, 4))

            value = tk.Label(
                card, text="KES 0.00", bg="white", fg=color,
                font=("Segoe UI", 19, "bold")
            )
            value.pack(anchor="w", padx=15, pady=(0, 14))
            self.card_values[key] = value

        toolbar = tk.Frame(body, bg="#f3f6fb")
        toolbar.pack(fill="x", pady=(0, 12))

        tk.Label(
            toolbar, text="TRANSACTION HISTORY",
            bg="#f3f6fb", fg="#102a43",
            font=("Segoe UI", 15, "bold")
        ).pack(side="left")

        self.search_var = tk.StringVar()
        search = tk.Entry(
            toolbar, textvariable=self.search_var,
            font=("Segoe UI", 10), width=25,
            relief="solid", bd=1
        )
        search.pack(side="left", padx=(25, 8), ipady=6)
        search.insert(0, "")
        search.bind("<KeyRelease>", lambda event: self.show_rows())

        self.category_var = tk.StringVar(value="ALL")
        self.category_filter = ttk.Combobox(
            toolbar,
            textvariable=self.category_var,
            values=[
                "ALL", "RECEIVED", "SENT", "WITHDRAWAL",
                "DEPOSIT", "PAYBILL", "BUY_GOODS",
                "AIRTIME", "UNCLASSIFIED"
            ],
            state="readonly",
            width=16
        )
        self.category_filter.pack(side="left", padx=5)
        self.category_filter.bind(
            "<<ComboboxSelected>>",
            lambda event: self.show_rows()
        )

        ttk.Button(toolbar, text="Refresh", command=self.refresh).pack(side="left", padx=4)
        ttk.Button(
            toolbar,
            text="Cloud Sync",
            command=lambda: open_cloud_sync(self.root)
        ).pack(side="left", padx=4)

        ttk.Button(toolbar, text="Export CSV", command=self.export_csv).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Monthly Chart", command=self.show_monthly_chart).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Financial Summary", command=self.show_financial_summary).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Advanced Analytics",
                   command=self.show_advanced_analytics).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Financial Charts",
                   command=self.show_financial_charts).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Transaction Insights",
                   command=self.show_transaction_insights).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Export PDF",
                   command=self.export_pdf_report).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Export Excel", command=self.export_excel).pack(side="left", padx=4)

        dashboard_bar = tk.Frame(body, bg="#f3f6fb")
        dashboard_bar.pack(fill="x", pady=(0, 10))

        ttk.Button(
            dashboard_bar,
            text="Professional Financial Dashboard",
            command=self.show_professional_dashboard
        ).pack(side="left", padx=5)

        ttk.Button(
            dashboard_bar,
            text="Transaction Audit History",
            command=self.show_audit_history
        ).pack(side="left", padx=5)

        backup_bar = tk.Frame(body, bg="#f3f6fb")
        backup_bar.pack(fill="x", pady=(0, 12))

        tk.Label(
            backup_bar,
            text="DATABASE PROTECTION",
            bg="#f3f6fb",
            fg="#102a43",
            font=("Segoe UI", 10, "bold")
        ).pack(side="left", padx=(0, 15))

        ttk.Button(
            backup_bar,
            text="Backup Database",
            command=self.backup_database
        ).pack(side="left", padx=5)

        ttk.Button(
            backup_bar,
            text="Restore Database",
            command=self.restore_database
        ).pack(side="left", padx=5)

        ttk.Button(
            backup_bar,
            text="Backup History",
            command=self.show_backup_history
        ).pack(side="left", padx=5)

        date_filter_frame = tk.Frame(body, bg="#f3f6fb")
        date_filter_frame.pack(fill="x", pady=(0, 10))

        self.start_date_var = tk.StringVar()
        self.end_date_var = tk.StringVar()

        tk.Label(date_filter_frame, text="FROM (YYYY-MM-DD)", bg="#f3f6fb",
                 fg="#64748b", font=("Segoe UI", 8, "bold")).pack(side="left")

        tk.Entry(date_filter_frame, textvariable=self.start_date_var,
                 width=13).pack(side="left", padx=(5, 12), ipady=4)

        tk.Label(date_filter_frame, text="TO (YYYY-MM-DD)", bg="#f3f6fb",
                 fg="#64748b", font=("Segoe UI", 8, "bold")).pack(side="left")

        tk.Entry(date_filter_frame, textvariable=self.end_date_var,
                 width=13).pack(side="left", padx=5, ipady=4)

        ttk.Button(date_filter_frame, text="Apply Dates",
                   command=self.apply_date_filter).pack(side="left", padx=5)

        ttk.Button(date_filter_frame, text="Clear Dates",
                   command=self.clear_date_filter).pack(side="left", padx=5)

        amount_filter_frame = tk.Frame(body, bg="#f3f6fb")
        amount_filter_frame.pack(fill="x", pady=(0, 10))

        self.min_amount_var = tk.StringVar()
        self.max_amount_var = tk.StringVar()
        self.min_amount_filter = None
        self.max_amount_filter = None

        tk.Label(
            amount_filter_frame,
            text="MIN AMOUNT (KES)",
            bg="#f3f6fb",
            fg="#64748b",
            font=("Segoe UI", 8, "bold")
        ).pack(side="left")

        tk.Entry(
            amount_filter_frame,
            textvariable=self.min_amount_var,
            width=14
        ).pack(side="left", padx=(5, 15), ipady=4)

        tk.Label(
            amount_filter_frame,
            text="MAX AMOUNT (KES)",
            bg="#f3f6fb",
            fg="#64748b",
            font=("Segoe UI", 8, "bold")
        ).pack(side="left")

        tk.Entry(
            amount_filter_frame,
            textvariable=self.max_amount_var,
            width=14
        ).pack(side="left", padx=5, ipady=4)

        ttk.Button(
            amount_filter_frame,
            text="Apply Amounts",
            command=self.apply_amount_filter
        ).pack(side="left", padx=5)

        ttk.Button(
            amount_filter_frame,
            text="Clear Amounts",
            command=self.clear_amount_filter
        ).pack(side="left", padx=5)

        table_frame = tk.Frame(body, bg="white")
        table_frame.pack(fill="both", expand=True)

        columns = ("reference", "type", "amount", "person", "date")
        self.table = ttk.Treeview(
            table_frame, columns=columns,
            show="headings", height=15
        )

        headings = {
            "reference": "TRANSACTION REF",
            "type": "TYPE",
            "amount": "AMOUNT (KES)",
            "person": "SENDER / RECIPIENT",
            "date": "DATE & TIME (EAT)"
        }

        widths = {
            "reference": 170,
            "type": 125,
            "amount": 140,
            "person": 250,
            "date": 260
        }

        for col in columns:
            self.table.heading(
                col,
                text=headings[col],
                command=lambda c=col: self.sort_transactions(c)
            )
            self.table.column(col, width=widths[col], anchor="w")

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(side="left", fill="both", expand=True)
        self.table.bind("<<TreeviewSelect>>", self.show_transaction_details)
        scrollbar.pack(side="right", fill="y")

        self.table.tag_configure("RECEIVED", foreground="#087f5b")
        self.table.tag_configure("SENT", foreground="#c2410c")
        self.table.tag_configure("UNCLASSIFIED", foreground="#64748b")
        self.table.tag_configure("WITHDRAWAL", foreground="#b45309")
        self.table.tag_configure("DEPOSIT", foreground="#0f766e")
        self.table.tag_configure("PAYBILL", foreground="#7c3aed")
        self.table.tag_configure("BUY_GOODS", foreground="#2563eb")
        self.table.tag_configure("AIRTIME", foreground="#be185d")

        footer = tk.Label(
            body,
            text="Private local archive | Times displayed in East Africa Time (UTC+3)",
            bg="#f3f6fb", fg="#64748b",
            font=("Segoe UI", 9)
        )
        footer.pack(anchor="w", pady=(10, 0))


    def show_backup_history(self):
        window = tk.Toplevel(self.root)
        window.title("M-PESA Backup History")
        window.geometry("950x520")
        window.minsize(750, 400)
        window.configure(bg="#f3f6fb")

        tk.Label(
            window,
            text="DATABASE BACKUP HISTORY",
            font=("Segoe UI", 16, "bold"),
            bg="#f3f6fb",
            fg="#102a43"
        ).pack(anchor="w", padx=18, pady=(15, 5))

        tk.Label(
            window,
            text="Review automatic, manual and safety database backups.",
            font=("Segoe UI", 10),
            bg="#f3f6fb",
            fg="#52606d"
        ).pack(anchor="w", padx=18, pady=(0, 12))

        table_frame = tk.Frame(window, bg="#f3f6fb")
        table_frame.pack(fill="both", expand=True, padx=18, pady=5)

        columns = ("name", "type", "date", "size", "integrity")
        tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            height=14
        )

        headings = {
            "name": ("Backup File", 300),
            "type": ("Backup Type", 120),
            "date": ("Date Created", 180),
            "size": ("Size", 100),
            "integrity": ("Integrity", 120)
        }

        for column, details in headings.items():
            tree.heading(column, text=details[0])
            tree.column(column, width=details[1], anchor="w")

        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=tree.yview
        )
        tree.configure(yscrollcommand=scrollbar.set)

        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def refresh_history():
            tree.delete(*tree.get_children())

            backup_dir = ROOT / "database" / "backups"
            backup_dir.mkdir(parents=True, exist_ok=True)

            files = sorted(
                backup_dir.glob("*.db"),
                key=lambda item: item.stat().st_mtime,
                reverse=True
            )

            for backup_file in files:
                name = backup_file.name.lower()

                if name.startswith("mpesa_daily_backup_"):
                    backup_type = "Automatic"
                elif name.startswith("mpesa_backup_"):
                    backup_type = "Manual"
                elif name.startswith("before_restore_"):
                    backup_type = "Restore Safety"
                elif name.startswith("before_change_"):
                    backup_type = "Change Safety"
                else:
                    backup_type = "Other"

                created = datetime.fromtimestamp(
                    backup_file.stat().st_mtime
                ).strftime("%Y-%m-%d %H:%M:%S")

                size = f"{backup_file.stat().st_size / 1024:.1f} KB"

                integrity = "Checking..."

                try:
                    connection = sqlite3.connect(
                        f"file:{backup_file.resolve().as_posix()}?mode=ro",
                        uri=True,
                        timeout=5
                    )
                    try:
                        result = connection.execute(
                            "PRAGMA integrity_check"
                        ).fetchone()

                        tables = {
                            row[0] for row in connection.execute(
                                "SELECT name FROM sqlite_master "
                                "WHERE type='table'"
                            ).fetchall()
                        }

                        integrity = (
                            "Valid"
                            if result and result[0] == "ok"
                            and "transactions" in tables
                            else "Invalid"
                        )
                    finally:
                        connection.close()

                except Exception:
                    integrity = "Unreadable"

                tree.insert(
                    "",
                    "end",
                    values=(
                        backup_file.name,
                        backup_type,
                        created,
                        size,
                        integrity
                    )
                )

            status_label.config(
                text=f"{len(files)} backup file(s) found."
            )

        status_label = tk.Label(
            window,
            text="",
            bg="#f3f6fb",
            fg="#334e68",
            font=("Segoe UI", 9)
        )
        status_label.pack(anchor="w", padx=18, pady=5)

        controls = tk.Frame(window, bg="#f3f6fb")
        controls.pack(fill="x", padx=18, pady=(5, 15))

        ttk.Button(
            controls,
            text="Refresh History",
            command=refresh_history
        ).pack(side="left", padx=5)

        ttk.Button(
            controls,
            text="Open Backup Folder",
            command=lambda: os.startfile(
                str(ROOT / "database" / "backups")
            )
        ).pack(side="left", padx=5)

        ttk.Button(
            controls,
            text="Close",
            command=window.destroy
        ).pack(side="right", padx=5)

        refresh_history()

    def backup_database(self):
        try:
            if not DB.exists():
                messagebox.showerror(
                    "Backup Error",
                    f"Database not found:\n{DB}"
                )
                return

            backup_dir = ROOT / "database" / "backups"
            backup_dir.mkdir(parents=True, exist_ok=True)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            destination = backup_dir / f"mpesa_backup_{timestamp}.db"

            source_connection = sqlite3.connect(DB)
            backup_connection = sqlite3.connect(destination)

            try:
                source_connection.backup(backup_connection)
            finally:
                backup_connection.close()
                source_connection.close()

            messagebox.showinfo(
                "Backup Successful",
                f"Database backup created successfully:\n{destination}"
            )

        except Exception as error:
            messagebox.showerror("Backup Error", str(error))

    def restore_database(self):
        try:
            backup_dir = ROOT / "database" / "backups"
            backup_dir.mkdir(parents=True, exist_ok=True)

            selected = filedialog.askopenfilename(
                title="Select M-PESA Database Backup",
                initialdir=backup_dir,
                filetypes=[("SQLite database", "*.db"), ("All files", "*.*")]
            )

            if not selected:
                return

            selected_path = Path(selected)

            if selected_path.resolve() == DB.resolve():
                messagebox.showerror(
                    "Restore Error",
                    "You cannot restore the active database from itself."
                )
                return

            test_connection = sqlite3.connect(
                f"file:{selected_path.resolve().as_posix()}?mode=ro",
                uri=True
            )

            try:
                integrity = test_connection.execute(
                    "PRAGMA integrity_check"
                ).fetchone()[0]

                tables = {
                    row[0] for row in test_connection.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }

                if integrity != "ok" or "transactions" not in tables:
                    raise ValueError(
                        "The selected file is not a valid M-PESA database backup."
                    )
            finally:
                test_connection.close()

            confirm = messagebox.askyesno(
                "Confirm Database Restore",
                "Restoring will replace the current transaction database.\n\n"
                "A safety backup of the current database will be created first.\n\n"
                "Continue?"
            )

            if not confirm:
                return

            safety_dir = ROOT / "database" / "backups"
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            safety_file = safety_dir / f"before_restore_{timestamp}.db"

            current_connection = sqlite3.connect(DB)
            safety_connection = sqlite3.connect(safety_file)

            try:
                current_connection.backup(safety_connection)
            finally:
                safety_connection.close()
                current_connection.close()

            temporary_file = DB.with_name("mpesa_restore_temp.db")

            try:
                shutil.copy2(selected_path, temporary_file)

                validation_connection = sqlite3.connect(temporary_file)
                try:
                    check = validation_connection.execute(
                        "PRAGMA integrity_check"
                    ).fetchone()[0]
                    if check != "ok":
                        raise ValueError("Backup validation failed.")
                finally:
                    validation_connection.close()

                temporary_file.replace(DB)

            finally:
                if temporary_file.exists():
                    temporary_file.unlink()

            self.refresh()

            messagebox.showinfo(
                "Restore Successful",
                "Database restored successfully.\n\n"
                f"Restored from:\n{selected_path}\n\n"
                f"Previous database safety copy:\n{safety_file}"
            )

        except Exception as error:
            messagebox.showerror("Restore Error", str(error))

    def load_data(self):
        if not DB.exists():
            raise FileNotFoundError(f"Database not found: {DB}")

        connection = sqlite3.connect(DB)
        connection.row_factory = sqlite3.Row

        try:
            rows = connection.execute("""
                SELECT id, transaction_code, amount, phone_number,
                       recipient, transaction_date, created_at, message,
                       transaction_type, transaction_cost, account_balance
                FROM transactions
                ORDER BY id DESC
            """).fetchall()
        finally:
            connection.close()

        return [dict(row) for row in rows]

    def refresh(self):
        try:
            self.transactions = self.load_data()
            self.update_dashboard()
            self.show_rows()
        except Exception as error:
            messagebox.showerror("Loading error", str(error))

    def update_dashboard(self):
        received = 0.0
        sent = 0.0

        for item in self.transactions:
            amount = float(item["amount"] or 0)
            kind = classify(item["message"], item.get("transaction_type"))

            if kind in ("RECEIVED", "DEPOSIT"):
                received += amount
            elif kind in ("SENT", "WITHDRAWAL", "PAYBILL", "BUY_GOODS", "AIRTIME"):
                sent += amount

        self.card_values["received"].config(text=f"KES {received:,.2f}")
        self.card_values["sent"].config(text=f"KES {sent:,.2f}")
        self.card_values["net"].config(text=f"KES {received - sent:,.2f}")
        self.card_values["count"].config(text=str(len(self.transactions)))

    def show_rows(self):
        for row in self.table.get_children():
            self.table.delete(row)

        query = self.search_var.get().strip().lower()
        selected_category = self.category_var.get()
        start_date = self.start_date_var.get().strip()
        end_date = self.end_date_var.get().strip()

        filtered_rows = []

        for item in self.transactions:
            message = item["message"] or ""
            kind = classify(message, item.get("transaction_type"))
            reference = item["transaction_code"] or "N/A"
            person = item["recipient"] or item["phone_number"] or "Not identified"
            date = local_time(item["transaction_date"], item["created_at"])
            amount = float(item["amount"] or 0)

            phone = item.get("phone_number") or ""
            searchable = f"{reference} {kind} {person} {phone} {message}".lower()

            if query and query not in searchable:
                continue

            if selected_category != "ALL" and kind != selected_category:
                continue

            date_value = item.get("transaction_date") or item.get("created_at")
            record_day = str(date_value)[:10] if date_value else ""

            if start_date and (not record_day or record_day < start_date):
                continue
            if end_date and (not record_day or record_day > end_date):
                continue

            if self.min_amount_filter is not None and amount < self.min_amount_filter:
                continue

            if self.max_amount_filter is not None and amount > self.max_amount_filter:
                continue

            sort_values = {
                "reference": str(reference).lower(),
                "type": str(kind).lower(),
                "amount": amount,
                "person": str(person).lower(),
                "date": str(date_value or "")
            }

            filtered_rows.append(
                (item, kind, reference, person, date, amount, sort_values)
            )

        if self.sort_column:
            column = self.sort_column
            filtered_rows.sort(
                key=lambda row: row[6][column],
                reverse=self.sort_reverse
            )

        for item, kind, reference, person, date, amount, _ in filtered_rows:
            self.table.insert(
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
            )

    def sort_transactions(self, column):
        if column not in ("reference", "type", "amount", "person", "date"):
            return

        if self.sort_column == column:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_column = column
            self.sort_reverse = False

        self.show_rows()

    def show_professional_dashboard(self):
        if not self.transactions:
            messagebox.showinfo(
                "Professional Dashboard",
                "No transaction records are available."
            )
            return

        monthly = {}
        daily = {}
        category_values = {}
        category_counts = {}

        total = 0.0
        received = 0.0
        spent = 0.0
        costs = 0.0
        amounts = []

        for item in self.transactions:
            amount = float(item.get("amount") or 0)
            cost = float(item.get("transaction_cost") or 0)

            kind = classify(
                item.get("message"),
                item.get("transaction_type")
            )

            total += amount
            costs += cost
            amounts.append(amount)

            category_values[kind] = (
                category_values.get(kind, 0) + amount
            )
            category_counts[kind] = (
                category_counts.get(kind, 0) + 1
            )

            if kind in ("RECEIVED", "DEPOSIT"):
                received += amount
            elif kind in (
                "SENT", "WITHDRAWAL", "PAYBILL",
                "BUY_GOODS", "AIRTIME"
            ):
                spent += amount

            date_value = (
                item.get("transaction_date")
                or item.get("created_at")
            )

            try:
                dt = datetime.fromisoformat(
                    str(date_value).replace("Z", "+00:00")
                )
                day = dt.strftime("%Y-%m-%d")
                month = dt.strftime("%Y-%m")

                if month not in monthly:
                    monthly[month] = {
                        "received": 0.0,
                        "spent": 0.0
                    }

                daily[day] = daily.get(day, 0) + 1

                if kind in ("RECEIVED", "DEPOSIT"):
                    monthly[month]["received"] += amount
                elif kind in (
                    "SENT", "WITHDRAWAL", "PAYBILL",
                    "BUY_GOODS", "AIRTIME"
                ):
                    monthly[month]["spent"] += amount

            except (ValueError, TypeError):
                pass

        average = total / len(amounts) if amounts else 0
        largest = max(amounts) if amounts else 0
        net = received - spent

        window = tk.Toplevel(self.root)
        window.title("M-PESA Professional Financial Dashboard")
        window.geometry("1200x850")
        window.minsize(950, 700)
        window.configure(bg="#f1f5f9")

        header = tk.Frame(
            window, bg="#102a43", height=85
        )
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="PROFESSIONAL FINANCIAL DASHBOARD",
            font=("Segoe UI", 20, "bold"),
            bg="#102a43",
            fg="white"
        ).pack(anchor="w", padx=25, pady=(15, 2))

        tk.Label(
            header,
            text="Your M-PESA financial performance at a glance",
            font=("Segoe UI", 10),
            bg="#102a43",
            fg="#a9d6e5"
        ).pack(anchor="w", padx=26)

        metrics = tk.Frame(window, bg="#f1f5f9")
        metrics.pack(fill="x", padx=15, pady=15)

        metric_data = [
            ("TOTAL VALUE", f"KES {total:,.2f}", "#1d4ed8"),
            ("NET CASH FLOW", f"KES {net:,.2f}", "#087f5b" if net >= 0 else "#c2410c"),
            ("AVERAGE TRANSACTION", f"KES {average:,.2f}", "#6d28d9"),
            ("LARGEST TRANSACTION", f"KES {largest:,.2f}", "#0f766e")
        ]

        for heading, value, color in metric_data:
            card = tk.Frame(
                metrics,
                bg="white",
                highlightbackground="#dce4ed",
                highlightthickness=1
            )
            card.pack(
                side="left",
                fill="both",
                expand=True,
                padx=5
            )

            tk.Label(
                card,
                text=heading,
                font=("Segoe UI", 9, "bold"),
                bg="white",
                fg="#64748b"
            ).pack(anchor="w", padx=12, pady=(12, 5))

            tk.Label(
                card,
                text=value,
                font=("Segoe UI", 15, "bold"),
                bg="white",
                fg=color
            ).pack(anchor="w", padx=12, pady=(0, 12))

        summary = tk.Frame(window, bg="#f1f5f9")
        summary.pack(fill="x", padx=20, pady=(0, 10))

        tk.Label(
            summary,
            text=(
                f"RECEIVED: KES {received:,.2f}     "
                f"SPENT: KES {spent:,.2f}     "
                f"RECORDED COSTS: KES {costs:,.2f}     "
                f"TRANSACTIONS: {len(self.transactions)}"
            ),
            font=("Segoe UI", 10, "bold"),
            bg="#e2e8f0",
            fg="#102a43",
            padx=12,
            pady=12
        ).pack(fill="x")

        chart_frame = tk.LabelFrame(
            window,
            text="FINANCIAL PERFORMANCE AND ACTIVITY",
            font=("Segoe UI", 11, "bold"),
            bg="white",
            fg="#102a43"
        )
        chart_frame.pack(
            fill="both",
            expand=True,
            padx=15,
            pady=(0, 15)
        )

        figure = Figure(figsize=(11, 6.2), dpi=100)
        figure.patch.set_facecolor("white")

        ax1 = figure.add_subplot(221)
        ax2 = figure.add_subplot(222)
        ax3 = figure.add_subplot(223)
        ax4 = figure.add_subplot(224)

        # Monthly income and expenditure.
        months = sorted(monthly.keys())

        if months:
            positions = list(range(len(months)))
            width = 0.36

            ax1.bar(
                [p - width / 2 for p in positions],
                [monthly[m]["received"] for m in months],
                width,
                label="Received"
            )
            ax1.bar(
                [p + width / 2 for p in positions],
                [monthly[m]["spent"] for m in months],
                width,
                label="Spent"
            )

            ax1.set_xticks(positions)
            ax1.set_xticklabels(months, rotation=30, ha="right")
            ax1.legend()
        else:
            ax1.text(0.5, 0.5, "No dated monthly records",
                     ha="center", va="center",
                     transform=ax1.transAxes)

        ax1.set_title("Monthly Income vs Expenditure")
        ax1.set_ylabel("KES")
        ax1.grid(axis="y", alpha=0.2)

        # Transaction category distribution.
        pie_data = {
            k: v for k, v in category_values.items() if v > 0
        }

        if pie_data:
            ax2.pie(
                list(pie_data.values()),
                labels=list(pie_data.keys()),
                autopct="%1.1f%%",
                startangle=90
            )
        else:
            ax2.text(0.5, 0.5, "No category values",
                     ha="center", va="center",
                     transform=ax2.transAxes)

        ax2.set_title("Transaction Value Distribution")

        # Daily transaction activity.
        days = sorted(daily.keys())[-10:]

        if days:
            ax3.plot(
                days,
                [daily[d] for d in days],
                marker="o",
                linewidth=2
            )
            ax3.set_xticks(range(len(days)))
            ax3.set_xticklabels(days, rotation=35, ha="right")
            ax3.set_ylabel("Transactions")
        else:
            ax3.text(0.5, 0.5, "No dated activity",
                     ha="center", va="center",
                     transform=ax3.transAxes)

        ax3.set_title("Daily Transaction Activity (Last 10 Dates)")
        ax3.grid(alpha=0.2)

        # Category transaction counts.
        count_items = sorted(
            category_counts.items(),
            key=lambda pair: pair[1],
            reverse=True
        )

        if count_items:
            ax4.barh(
                [x[0] for x in count_items],
                [x[1] for x in count_items]
            )
            ax4.invert_yaxis()
        else:
            ax4.text(0.5, 0.5, "No transaction categories",
                     ha="center", va="center",
                     transform=ax4.transAxes)

        ax4.set_title("Number of Transactions by Category")
        ax4.set_xlabel("Transaction count")
        ax4.grid(axis="x", alpha=0.2)

        figure.tight_layout(pad=3)

        chart_canvas = FigureCanvasTkAgg(
            figure,
            master=chart_frame
        )
        chart_canvas.draw()
        chart_canvas.get_tk_widget().pack(
            fill="both",
            expand=True,
            padx=8,
            pady=8
        )

        footer = tk.Label(
            window,
            text=(
                "M-PESA Analytics Pro | "
                "Personal financial records | "
                "Missing values are not estimated"
            ),
            bg="#102a43",
            fg="white",
            font=("Segoe UI", 9),
            pady=10
        )
        footer.pack(fill="x")

    def show_monthly_chart(self):
        monthly = {}

        for item in self.transactions:
            kind = classify(item["message"], item.get("transaction_type"))
            amount = float(item["amount"] or 0)

            date_value = item.get("transaction_date") or item.get("created_at")

            try:
                dt = datetime.fromisoformat(str(date_value))
                month = dt.strftime("%Y-%m")
            except (ValueError, TypeError):
                month = "Unknown"

            if month not in monthly:
                monthly[month] = {"received": 0.0, "spent": 0.0}

            if kind in ("RECEIVED", "DEPOSIT"):
                monthly[month]["received"] += amount
            elif kind in ("SENT", "WITHDRAWAL", "PAYBILL", "BUY_GOODS", "AIRTIME"):
                monthly[month]["spent"] += amount

        if not monthly:
            messagebox.showinfo("Monthly Chart", "No transaction data available.")
            return

        window = tk.Toplevel(self.root)
        window.title("M-PESA Monthly Financial Analysis")
        window.geometry("1000x650")
        window.configure(bg="#f3f6fb")

        tk.Label(
            window,
            text="MONTHLY FINANCIAL PERFORMANCE",
            font=("Segoe UI", 19, "bold"),
            bg="#f3f6fb",
            fg="#102a43"
        ).pack(pady=(20, 5))

        tk.Label(
            window,
            text="Received versus spent | Amounts in Kenya Shillings",
            font=("Segoe UI", 10),
            bg="#f3f6fb",
            fg="#64748b"
        ).pack(pady=(0, 15))

        legend = tk.Frame(window, bg="#f3f6fb")
        legend.pack()

        tk.Label(legend, text="â–  Received", fg="#087f5b",
                 bg="#f3f6fb", font=("Segoe UI", 10, "bold")).pack(side="left", padx=15)
        tk.Label(legend, text="â–  Spent", fg="#c2410c",
                 bg="#f3f6fb", font=("Segoe UI", 10, "bold")).pack(side="left", padx=15)

        canvas = tk.Canvas(
            window,
            width=940,
            height=400,
            bg="white",
            highlightthickness=1,
            highlightbackground="#dce4ed"
        )
        canvas.pack(padx=25, pady=20, fill="both", expand=True)

        months = sorted(monthly.keys())
        max_value = max(
            [max(v["received"], v["spent"]) for v in monthly.values()] + [1]
        )

        chart_left = 85
        chart_right = 900
        chart_top = 45
        chart_bottom = 320
        chart_height = chart_bottom - chart_top

        for i in range(5):
            y = chart_bottom - (chart_height * i / 4)
            value = max_value * i / 4

            canvas.create_line(chart_left, y, chart_right, y, fill="#e2e8f0")
            canvas.create_text(
                chart_left - 12, y,
                text=f"{value:,.0f}",
                anchor="e",
                fill="#64748b",
                font=("Segoe UI", 8)
            )

        group_width = (chart_right - chart_left) / len(months)
        bar_width = min(35, group_width * 0.3)

        for index, month in enumerate(months):
            values = monthly[month]
            center = chart_left + group_width * (index + 0.5)

            for offset, key, color in [
                (-bar_width / 2, "received", "#087f5b"),
                (bar_width / 2, "spent", "#c2410c")
            ]:
                amount = values[key]
                height = amount / max_value * chart_height
                x1 = center + offset - bar_width / 2
                x2 = center + offset + bar_width / 2
                y1 = chart_bottom - height

                canvas.create_rectangle(
                    x1, y1, x2, chart_bottom,
                    fill=color,
                    outline=""
                )

                if amount > 0:
                    canvas.create_text(
                        (x1 + x2) / 2,
                        max(chart_top - 5, y1 - 12),
                        text=f"{amount:,.0f}",
                        fill="#172033",
                        font=("Segoe UI", 8, "bold")
                    )

            canvas.create_text(
                center,
                chart_bottom + 22,
                text=month,
                fill="#172033",
                font=("Segoe UI", 9, "bold")
            )

        summary = tk.Frame(window, bg="white")
        summary.pack(fill="x", padx=25, pady=(0, 20))

        total_received = sum(v["received"] for v in monthly.values())
        total_spent = sum(v["spent"] for v in monthly.values())
        net = total_received - total_spent

        for heading, value, color in [
            ("TOTAL RECEIVED", total_received, "#087f5b"),
            ("TOTAL SPENT", total_spent, "#c2410c"),
            ("NET CASH FLOW", net, "#1d4ed8")
        ]:
            card = tk.Frame(summary, bg="white")
            card.pack(side="left", expand=True, fill="x", padx=10, pady=12)

            tk.Label(
                card, text=heading,
                bg="white", fg="#64748b",
                font=("Segoe UI", 9, "bold")
            ).pack()

            tk.Label(
                card, text=f"KES {value:,.2f}",
                bg="white", fg=color,
                font=("Segoe UI", 15, "bold")
            ).pack(pady=5)



    def apply_amount_filter(self):
        minimum_text = self.min_amount_var.get().strip()
        maximum_text = self.max_amount_var.get().strip()

        try:
            minimum = float(minimum_text) if minimum_text else None
            maximum = float(maximum_text) if maximum_text else None

            if minimum is not None and minimum < 0:
                raise ValueError("Minimum amount cannot be negative.")

            if maximum is not None and maximum < 0:
                raise ValueError("Maximum amount cannot be negative.")

            if (
                minimum is not None
                and maximum is not None
                and minimum > maximum
            ):
                raise ValueError(
                    "Minimum amount cannot exceed maximum amount."
                )

        except ValueError as error:
            messagebox.showerror(
                "Invalid Amount Filter",
                "Enter valid non-negative amounts.\n" + str(error)
            )
            return

        self.min_amount_filter = minimum
        self.max_amount_filter = maximum
        self.show_rows()

    def clear_amount_filter(self):
        self.min_amount_var.set("")
        self.max_amount_var.set("")
        self.min_amount_filter = None
        self.max_amount_filter = None
        self.show_rows()

    def apply_date_filter(self):
        start_date = self.start_date_var.get().strip()
        end_date = self.end_date_var.get().strip()

        try:
            if start_date:
                datetime.strptime(start_date, "%Y-%m-%d")
            if end_date:
                datetime.strptime(end_date, "%Y-%m-%d")
            if start_date and end_date and start_date > end_date:
                raise ValueError("The start date cannot be after the end date.")
        except ValueError as error:
            messagebox.showerror(
                "Invalid date",
                "Use YYYY-MM-DD format and check the date range.\n" + str(error)
            )
            return

        self.show_rows()

    def clear_date_filter(self):
        self.start_date_var.set("")
        self.end_date_var.set("")
        self.show_rows()

    def show_financial_summary(self):
        received = 0.0
        spent = 0.0
        costs = 0.0
        categories = {}

        for item in self.transactions:
            kind = classify(item.get("message"), item.get("transaction_type"))
            amount = float(item.get("amount") or 0)
            cost = float(item.get("transaction_cost") or 0)

            categories[kind] = categories.get(kind, 0) + 1
            costs += cost

            if kind in ("RECEIVED", "DEPOSIT"):
                received += amount
            elif kind in ("SENT", "WITHDRAWAL", "PAYBILL", "BUY_GOODS", "AIRTIME"):
                spent += amount

        total_amount = sum(
            float(item.get("amount") or 0)
            for item in self.transactions
        )

        average_amount = (
            total_amount / len(self.transactions)
            if self.transactions else 0
        )

        largest_amount = max(
            (float(item.get("amount") or 0)
             for item in self.transactions),
            default=0
        )

        latest_balance = next(
            (
                item.get("account_balance")
                for item in self.transactions
                if item.get("account_balance") is not None
            ),
            None
        )

        window = tk.Toplevel(self.root)
        window.title("M-PESA Financial Summary")
        window.geometry("600x580")
        window.configure(bg="#f3f6fb")

        tk.Label(
            window, text="FINANCIAL SUMMARY",
            font=("Segoe UI", 19, "bold"),
            bg="#102a43", fg="white", pady=18
        ).pack(fill="x")

        panel = tk.Frame(window, bg="white")
        panel.pack(fill="both", expand=True, padx=20, pady=20)

        values = [
            ("Total transactions", str(len(self.transactions))),
            ("Total received", f"KES {received:,.2f}"),
            ("Total spent", f"KES {spent:,.2f}"),
            ("Net cash flow", f"KES {received - spent:,.2f}"),
            ("Transaction costs", f"KES {costs:,.2f}"),
            ("Total transaction value", f"KES {total_amount:,.2f}"),
            ("Average transaction", f"KES {average_amount:,.2f}"),
            ("Largest transaction", f"KES {largest_amount:,.2f}"),
            (
                "Latest recorded balance",
                f"KES {float(latest_balance):,.2f}"
                if latest_balance is not None
                else "Not recorded yet"
            )
        ]

        for label, value in values:
            row = tk.Frame(panel, bg="white")
            row.pack(fill="x", padx=15, pady=10)

            tk.Label(row, text=label.upper(), bg="white", fg="#64748b",
                     font=("Segoe UI", 9, "bold")).pack(side="left")

            tk.Label(row, text=value, bg="white", fg="#102a43",
                     font=("Segoe UI", 11, "bold")).pack(side="right")

        ttk.Separator(panel).pack(fill="x", padx=15, pady=10)

        tk.Label(panel, text="TRANSACTION CATEGORY COUNTS",
                 bg="white", fg="#102a43",
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=15, pady=5)

        for kind, count in sorted(categories.items()):
            tk.Label(panel, text=f"{kind}: {count}",
                     bg="white", fg="#475569",
                     font=("Segoe UI", 10)).pack(anchor="w", padx=25, pady=2)

        tk.Label(
            window,
            text="Summary covers all imported transactions, not just filtered rows.",
            bg="#f3f6fb", fg="#64748b",
            font=("Segoe UI", 9)
        ).pack(pady=(0, 15))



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


    def show_audit_history(self):
        window = tk.Toplevel(self.root)
        window.title("Transaction Audit History")
        window.geometry("1050x700")
        window.minsize(800, 550)
        window.configure(bg="#f3f6fb")

        header = tk.Frame(window, bg="#102a43", height=75)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="TRANSACTION AUDIT HISTORY",
            bg="#102a43",
            fg="white",
            font=("Segoe UI", 17, "bold")
        ).pack(side="left", padx=22, pady=20)

        tk.Label(
            window,
            text="A record of transaction edits and deletions.",
            bg="#f3f6fb",
            fg="#526579",
            font=("Segoe UI", 10)
        ).pack(anchor="w", padx=15, pady=(12, 8))

        table_frame = tk.Frame(window, bg="#f3f6fb")
        table_frame.pack(fill="both", expand=True, padx=15, pady=5)

        columns = ("id", "transaction_id", "action", "changed_at")
        history = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            height=11
        )

        history.heading("id", text="AUDIT ID")
        history.heading("transaction_id", text="TRANSACTION ID")
        history.heading("action", text="ACTION")
        history.heading("changed_at", text="DATE AND TIME")

        history.column("id", width=85, anchor="center")
        history.column("transaction_id", width=130, anchor="center")
        history.column("action", width=120, anchor="center")
        history.column("changed_at", width=300, anchor="center")

        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=history.yview
        )
        history.configure(yscrollcommand=scrollbar.set)

        history.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        detail_label = tk.Label(
            window,
            text="SELECT AN AUDIT RECORD TO VIEW DETAILS",
            bg="#f3f6fb",
            fg="#102a43",
            font=("Segoe UI", 10, "bold")
        )
        detail_label.pack(anchor="w", padx=15, pady=(12, 5))

        details = tk.Text(
            window,
            height=13,
            wrap="word",
            font=("Consolas", 9),
            bg="white",
            fg="#243b53",
            relief="solid",
            borderwidth=1
        )
        details.pack(fill="both", expand=True, padx=15, pady=(0, 15))
        details.insert("1.0", "Select a record above to inspect its history.")
        details.configure(state="disabled")

        try:
            with sqlite3.connect(DB) as connection:
                rows = connection.execute("""
                    SELECT id, transaction_id, action, changed_at
                    FROM transaction_audit
                    ORDER BY id DESC
                """).fetchall()

            for row in rows:
                history.insert("", "end", iid=str(row[0]), values=row)

            if not rows:
                details.configure(state="normal")
                details.delete("1.0", "end")
                details.insert("1.0", "No transaction changes have been recorded yet.")
                details.configure(state="disabled")

        except Exception as error:
            messagebox.showerror(
                "Audit History Error",
                str(error),
                parent=window
            )
            window.destroy()
            return

        def show_selected_audit(event=None):
            selected = history.selection()
            if not selected:
                return

            audit_id = int(selected[0])

            try:
                with sqlite3.connect(DB) as connection:
                    connection.row_factory = sqlite3.Row
                    record = connection.execute("""
                        SELECT *
                        FROM transaction_audit
                        WHERE id = ?
                    """, (audit_id,)).fetchone()

                if record is None:
                    return

                old_data = json.loads(record["old_data"]) if record["old_data"] else None
                new_data = json.loads(record["new_data"]) if record["new_data"] else None

                output = (
                    f"AUDIT RECORD: {record['id']}\n"
                    f"TRANSACTION ID: {record['transaction_id']}\n"
                    f"ACTION: {record['action']}\n"
                    f"DATE AND TIME: {record['changed_at']}\n\n"
                    f"{'=' * 65}\n"
                    "PREVIOUS DATA\n"
                    f"{'=' * 65}\n"
                    f"{json.dumps(old_data, indent=4, ensure_ascii=False, default=str)}\n\n"
                    f"{'=' * 65}\n"
                    "UPDATED DATA\n"
                    f"{'=' * 65}\n"
                    f"{json.dumps(new_data, indent=4, ensure_ascii=False, default=str) if new_data else 'No updated data (record was deleted).'}"
                )

                details.configure(state="normal")
                details.delete("1.0", "end")
                details.insert("1.0", output)
                details.configure(state="disabled")

            except Exception as error:
                messagebox.showerror(
                    "Audit Detail Error",
                    str(error),
                    parent=window
                )

        history.bind("<<TreeviewSelect>>", show_selected_audit)

    def show_transaction_details(self, event=None):
        selected = self.table.selection()

        if not selected:
            return

        values = self.table.item(selected[0], "values")

        if not values:
            return

        try:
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

        reference = item.get("transaction_code") or "N/A"

        if item is None:
            return

        kind = classify(item.get("message"), item.get("transaction_type"))
        amount = float(item.get("amount") or 0)
        cost = item.get("transaction_cost")
        balance = item.get("account_balance")
        person = item.get("recipient") or item.get("phone_number") or "Not identified"
        date = local_time(item.get("transaction_date"), item.get("created_at"))

        window = tk.Toplevel(self.root)
        window.title("Transaction Details")
        window.geometry("650x650")
        window.minsize(500, 500)
        window.configure(bg="#f3f6fb")

        tk.Label(
            window,
            text="TRANSACTION DETAILS",
            font=("Segoe UI", 19, "bold"),
            bg="#102a43",
            fg="white",
            pady=18
        ).pack(fill="x")

        details = tk.Frame(window, bg="white")
        details.pack(fill="x", padx=20, pady=20)

        fields = [
            ("REFERENCE", reference),
            ("CATEGORY", kind),
            ("AMOUNT", f"KES {amount:,.2f}"),
            ("SENDER / RECIPIENT", person),
            ("DATE & TIME (EAT)", date),
            ("TRANSACTION COST", f"KES {float(cost):,.2f}" if cost is not None else "Not recorded"),
            ("ACCOUNT BALANCE", f"KES {float(balance):,.2f}" if balance is not None else "Not recorded")
        ]

        for label, value in fields:
            row = tk.Frame(details, bg="white")
            row.pack(fill="x", padx=15, pady=9)

            tk.Label(
                row, text=label,
                font=("Segoe UI", 9, "bold"),
                fg="#64748b", bg="white",
                width=23, anchor="w"
            ).pack(side="left")

            tk.Label(
                row, text=str(value),
                font=("Segoe UI", 10, "bold"),
                fg="#172033", bg="white",
                wraplength=350, justify="left"
            ).pack(side="left", fill="x", expand=True)

        tk.Label(
            window,
            text="ORIGINAL M-PESA MESSAGE",
            font=("Segoe UI", 10, "bold"),
            bg="#f3f6fb",
            fg="#102a43"
        ).pack(anchor="w", padx=22, pady=(5, 5))

        message_box = tk.Text(
            window,
            height=7,
            wrap="word",
            font=("Segoe UI", 10),
            bg="white",
            fg="#172033",
            relief="solid",
            bd=1
        )
        message_box.pack(fill="both", expand=True, padx=20, pady=(0, 15))
        message_box.insert("1.0", item.get("message") or "No original message available.")
        message_box.config(state="disabled")

        actions = tk.Frame(window, bg="#f3f6fb")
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
        ).pack(side="right", padx=5)


    def show_advanced_analytics(self):
        records = []

        for item in self.transactions:
            amount = float(item.get("amount") or 0)
            kind = classify(
                item.get("message"),
                item.get("transaction_type")
            )
            date_value = (
                item.get("transaction_date")
                or item.get("created_at")
            )
            day = str(date_value)[:10] if date_value else "Unknown"
            month = day[:7] if day != "Unknown" else "Unknown"

            records.append({
                "reference": item.get("transaction_code") or "N/A",
                "amount": amount,
                "type": kind,
                "day": day,
                "month": month,
                "person": (
                    item.get("recipient")
                    or item.get("phone_number")
                    or "Not identified"
                )
            })

        received_types = ("RECEIVED", "DEPOSIT")
        spent_types = (
            "SENT", "WITHDRAWAL", "PAYBILL",
            "BUY_GOODS", "AIRTIME"
        )

        received = sum(
            r["amount"] for r in records
            if r["type"] in received_types
        )
        spent = sum(
            r["amount"] for r in records
            if r["type"] in spent_types
        )

        total = sum(r["amount"] for r in records)
        average = total / len(records) if records else 0
        largest = max(records, key=lambda r: r["amount"], default=None)

        categories = {}
        daily = {}

        for record in records:
            kind = record["type"]
            categories[kind] = categories.get(kind, 0) + record["amount"]

            if record["day"] != "Unknown":
                daily[record["day"]] = daily.get(record["day"], 0) + record["amount"]

        window = tk.Toplevel(self.root)
        window.title("M-PESA Advanced Analytics")
        window.geometry("1050x760")
        window.configure(bg="#f1f5f9")

        header = tk.Frame(window, bg="#102a43", height=85)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="ADVANCED ANALYTICS DASHBOARD",
            font=("Segoe UI", 20, "bold"),
            bg="#102a43",
            fg="white"
        ).pack(pady=22)

        summary = tk.Frame(window, bg="#f1f5f9")
        summary.pack(fill="x", padx=18, pady=15)

        cards = [
            ("TOTAL VALUE", f"KES {total:,.2f}"),
            ("AVERAGE VALUE", f"KES {average:,.2f}"),
            ("LARGEST TRANSACTION",
             f"KES {largest['amount']:,.2f}" if largest else "KES 0.00"),
            ("NET CASH FLOW", f"KES {received-spent:,.2f}")
        ]

        for index, (label, value) in enumerate(cards):
            card = tk.Frame(summary, bg="white", padx=15, pady=15)
            card.grid(row=0, column=index, padx=6, sticky="nsew")
            summary.grid_columnconfigure(index, weight=1)

            tk.Label(
                card, text=label,
                font=("Segoe UI", 9, "bold"),
                bg="white", fg="#64748b"
            ).pack(anchor="w")

            tk.Label(
                card, text=value,
                font=("Segoe UI", 14, "bold"),
                bg="white", fg="#102a43"
            ).pack(anchor="w", pady=(8, 0))

        content = tk.Frame(window, bg="#f1f5f9")
        content.pack(fill="both", expand=True, padx=20, pady=8)

        category_panel = tk.LabelFrame(
            content, text="TRANSACTION CATEGORY BREAKDOWN",
            font=("Segoe UI", 11, "bold"),
            bg="white", fg="#102a43", padx=15, pady=12
        )
        category_panel.pack(fill="x", pady=8)

        if categories:
            for kind, value in sorted(categories.items()):
                row = tk.Frame(category_panel, bg="white")
                row.pack(fill="x", pady=4)

                tk.Label(
                    row, text=kind, width=18, anchor="w",
                    bg="white", fg="#334155",
                    font=("Segoe UI", 10, "bold")
                ).pack(side="left")

                tk.Label(
                    row, text=f"KES {value:,.2f}",
                    bg="white", fg="#102a43",
                    font=("Segoe UI", 10)
                ).pack(side="right")
        else:
            tk.Label(
                category_panel, text="No category data available.",
                bg="white"
            ).pack(anchor="w")

        lower = tk.Frame(content, bg="#f1f5f9")
        lower.pack(fill="both", expand=True, pady=8)

        daily_panel = tk.LabelFrame(
            lower, text="DAILY TRANSACTION ACTIVITY",
            font=("Segoe UI", 11, "bold"),
            bg="white", fg="#102a43", padx=12, pady=10
        )
        daily_panel.pack(side="left", fill="both", expand=True, padx=(0, 8))

        if daily:
            for day, value in sorted(daily.items()):
                tk.Label(
                    daily_panel,
                    text=f"{day}     KES {value:,.2f}",
                    bg="white", fg="#334155",
                    font=("Segoe UI", 10)
                ).pack(anchor="w", pady=3)
        else:
            tk.Label(
                daily_panel, text="Transaction dates not recorded.",
                bg="white"
            ).pack(anchor="w")

        top_panel = tk.LabelFrame(
            lower, text="TOP 5 TRANSACTIONS",
            font=("Segoe UI", 11, "bold"),
            bg="white", fg="#102a43", padx=12, pady=10
        )
        top_panel.pack(side="left", fill="both", expand=True, padx=(8, 0))

        top_records = sorted(
            records, key=lambda r: r["amount"], reverse=True
        )[:5]

        if top_records:
            for index, record in enumerate(top_records, start=1):
                tk.Label(
                    top_panel,
                    text=(
                        f"{index}. {record['reference']}  |  "
                        f"{record['type']}  |  "
                        f"KES {record['amount']:,.2f}"
                    ),
                    bg="white", fg="#334155",
                    font=("Segoe UI", 9)
                ).pack(anchor="w", pady=4)
        else:
            tk.Label(
                top_panel, text="No transactions available.",
                bg="white"
            ).pack(anchor="w")

        footer = tk.Label(
            window,
            text=(
                f"Transactions: {len(records)}     "
                f"Received: KES {received:,.2f}     "
                f"Spent: KES {spent:,.2f}"
            ),
            bg="#102a43", fg="white",
            font=("Segoe UI", 10, "bold"), pady=12
        )
        footer.pack(fill="x")



    def show_transaction_insights(self):
        from collections import defaultdict

        received_types = {"RECEIVED", "DEPOSIT"}
        spent_types = {"SENT", "WITHDRAWAL", "PAYBILL", "BUY_GOODS", "AIRTIME"}
        recipient_types = {"SENT", "PAYBILL", "BUY_GOODS", "AIRTIME"}

        daily = defaultdict(lambda: {"received": 0.0, "spent": 0.0})
        weekly = defaultdict(lambda: {"received": 0.0, "spent": 0.0})
        monthly = defaultdict(lambda: {"received": 0.0, "spent": 0.0})
        recipients = defaultdict(lambda: {"count": 0, "total": 0.0})
        categories = defaultdict(lambda: {"count": 0, "total": 0.0})

        total_received = 0.0
        total_spent = 0.0
        missing_dates = 0
        missing_people = 0
        valid_dates = 0

        for item in self.transactions:
            try:
                amount = float(item.get("amount") or 0)
            except (ValueError, TypeError):
                amount = 0.0

            kind = classify(item.get("message"), item.get("transaction_type"))
            categories[kind]["count"] += 1
            categories[kind]["total"] += amount

            if kind in received_types:
                total_received += amount
            elif kind in spent_types:
                total_spent += amount

            raw_date = item.get("transaction_date")
            parsed_date = None

            if raw_date:
                try:
                    parsed_date = datetime.fromisoformat(
                        str(raw_date).replace("Z", "+00:00")
                    ).date()
                except (ValueError, TypeError):
                    parsed_date = None

            if parsed_date:
                valid_dates += 1
                day_key = parsed_date.isoformat()
                iso = parsed_date.isocalendar()
                week_key = f"{iso.year}-W{iso.week:02d}"
                month_key = parsed_date.strftime("%Y-%m")

                if kind in received_types:
                    daily[day_key]["received"] += amount
                    weekly[week_key]["received"] += amount
                    monthly[month_key]["received"] += amount
                elif kind in spent_types:
                    daily[day_key]["spent"] += amount
                    weekly[week_key]["spent"] += amount
                    monthly[month_key]["spent"] += amount
            else:
                missing_dates += 1

            person = (
                item.get("recipient")
                or item.get("phone_number")
            )
            if not person:
                missing_people += 1

            if person and kind in recipient_types:
                recipients[str(person)]["count"] += 1
                recipients[str(person)]["total"] += amount

        window = tk.Toplevel(self.root)
        window.title("M-PESA Transaction Insights")
        window.geometry("1100x760")
        window.minsize(850, 600)
        window.configure(bg="#f1f5f9")

        header = tk.Frame(window, bg="#102a43", padx=20, pady=16)
        header.pack(fill="x")

        tk.Label(
            header,
            text="TRANSACTION INSIGHTS",
            font=("Segoe UI", 19, "bold"),
            bg="#102a43",
            fg="white"
        ).pack(anchor="w")

        tk.Label(
            header,
            text="Cash flow, recipient activity, categories and data quality",
            font=("Segoe UI", 10),
            bg="#102a43",
            fg="#d9e2ec"
        ).pack(anchor="w", pady=(4, 0))

        summary = tk.Frame(window, bg="#f1f5f9", padx=12, pady=12)
        summary.pack(fill="x")

        net = total_received - total_spent
        summary_items = [
            ("TRANSACTIONS", str(len(self.transactions))),
            ("MONEY RECEIVED", f"KES {total_received:,.2f}"),
            ("MONEY SPENT", f"KES {total_spent:,.2f}"),
            ("NET CASH FLOW", f"KES {net:,.2f}")
        ]

        for title, value in summary_items:
            card = tk.Frame(summary, bg="white", padx=12, pady=10)
            card.pack(side="left", fill="both", expand=True, padx=4)
            tk.Label(
                card, text=title, bg="white", fg="#627d98",
                font=("Segoe UI", 8, "bold")
            ).pack(anchor="w")
            tk.Label(
                card, text=value, bg="white", fg="#102a43",
                font=("Segoe UI", 12, "bold")
            ).pack(anchor="w", pady=(5, 0))

        notebook = ttk.Notebook(window)
        notebook.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        cash_tab = tk.Frame(notebook, bg="white", padx=12, pady=12)
        recipient_tab = tk.Frame(notebook, bg="white", padx=12, pady=12)
        category_tab = tk.Frame(notebook, bg="white", padx=12, pady=12)
        chart_tab = tk.Frame(notebook, bg="white", padx=12, pady=12)

        notebook.add(cash_tab, text="Cash Flow")
        notebook.add(recipient_tab, text="Top Recipients")
        notebook.add(category_tab, text="Categories & Data Quality")
        notebook.add(chart_tab, text="Cash Flow Charts")

        def add_tree(parent, columns, headings, height=12):
            tree = ttk.Treeview(
                parent,
                columns=columns,
                show="headings",
                height=height
            )
            for column, heading in zip(columns, headings):
                tree.heading(column, text=heading)
                tree.column(column, width=150, anchor="center")
            tree.pack(fill="both", expand=True, pady=(8, 0))
            return tree

        tk.Label(
            cash_tab,
            text="Daily, weekly and monthly cash flow",
            bg="white", fg="#102a43",
            font=("Segoe UI", 12, "bold")
        ).pack(anchor="w")

        cash_tree = add_tree(
            cash_tab,
            ("period_type", "period", "received", "spent", "net"),
            ("PERIOD TYPE", "PERIOD", "RECEIVED (KES)", "SPENT (KES)", "NET (KES)")
        )

        for label, dataset in (
            ("DAILY", daily),
            ("WEEKLY", weekly),
            ("MONTHLY", monthly)
        ):
            for period in sorted(dataset.keys(), reverse=True):
                values = dataset[period]
                incoming = values["received"]
                outgoing = values["spent"]
                cash_tree.insert(
                    "", "end",
                    values=(
                        label,
                        period,
                        f"{incoming:,.2f}",
                        f"{outgoing:,.2f}",
                        f"{incoming - outgoing:,.2f}"
                    )
                )

        if valid_dates == 0:
            tk.Label(
                cash_tab,
                text="No valid transaction dates are available. Add genuine transaction dates to enable dated cash-flow reports. Import timestamps are intentionally excluded.",
                bg="white", fg="#9b2c2c",
                font=("Segoe UI", 9),
                wraplength=900,
                justify="left"
            ).pack(anchor="w", pady=10)

        tk.Label(
            recipient_tab,
            text="Top 10 identified recipients by outgoing transaction value",
            bg="white", fg="#102a43",
            font=("Segoe UI", 12, "bold")
        ).pack(anchor="w")

        recipient_tree = add_tree(
            recipient_tab,
            ("person", "count", "total"),
            ("RECIPIENT / PHONE", "TRANSACTIONS", "TOTAL SENT (KES)")
        )

        ranked = sorted(
            recipients.items(),
            key=lambda entry: entry[1]["total"],
            reverse=True
        )[:10]

        for person, details in ranked:
            recipient_tree.insert(
                "", "end",
                values=(
                    person,
                    details["count"],
                    f'{details["total"]:,.2f}'
                )
            )

        if not ranked:
            tk.Label(
                recipient_tab,
                text="No identified outgoing recipients are available yet.",
                bg="white", fg="#627d98"
            ).pack(anchor="w", pady=10)

        tk.Label(
            category_tab,
            text="Transaction category frequency and value",
            bg="white", fg="#102a43",
            font=("Segoe UI", 12, "bold")
        ).pack(anchor="w")

        category_tree = add_tree(
            category_tab,
            ("category", "count", "total"),
            ("CATEGORY", "TRANSACTION COUNT", "TOTAL VALUE (KES)")
        )

        for category, details in sorted(
            categories.items(),
            key=lambda entry: entry[1]["count"],
            reverse=True
        ):
            category_tree.insert(
                "", "end",
                values=(
                    category,
                    details["count"],
                    f'{details["total"]:,.2f}'
                )
            )

        quality = tk.LabelFrame(
            category_tab,
            text="Data Quality",
            bg="white",
            fg="#102a43",
            padx=12,
            pady=10
        )
        quality.pack(fill="x", pady=(12, 0))

        quality_items = [
            f"Records with genuine transaction dates: {valid_dates}",
            f"Records missing or having invalid transaction dates: {missing_dates}",
            f"Records missing both recipient and phone number: {missing_people}",
            f"Records with recipient details: {len(self.transactions) - missing_people}"
        ]

        for item in quality_items:
            tk.Label(
                quality,
                text=item,
                bg="white",
                fg="#334e68",
                font=("Segoe UI", 9)
            ).pack(anchor="w", pady=2)

        tk.Label(
            quality,
            text="Note: created_at is not used for historical cash-flow periods.",
            bg="white",
            fg="#627d98",
            font=("Segoe UI", 9, "italic")
        ).pack(anchor="w", pady=(6, 0))


        # Interactive cash-flow date filters
        controls = tk.Frame(chart_tab, bg="white")
        controls.pack(fill="x", pady=(0, 10))

        tk.Label(
            controls,
            text="DATE RANGE:",
            bg="white",
            fg="#102a43",
            font=("Segoe UI", 9, "bold")
        ).pack(side="left", padx=(0, 6))

        range_var = tk.StringVar(value="All available dates")

        range_selector = ttk.Combobox(
            controls,
            textvariable=range_var,
            values=(
                "Last 7 days",
                "Last 30 days",
                "Last 90 days",
                "All available dates",
                "Custom range"
            ),
            state="readonly",
            width=20
        )
        range_selector.pack(side="left", padx=4)

        tk.Label(
            controls,
            text="From:",
            bg="white",
            fg="#334e68"
        ).pack(side="left", padx=(10, 3))

        start_entry = tk.Entry(controls, width=12)
        start_entry.pack(side="left", padx=3)
        start_entry.insert(0, "YYYY-MM-DD")

        tk.Label(
            controls,
            text="To:",
            bg="white",
            fg="#334e68"
        ).pack(side="left", padx=(6, 3))

        end_entry = tk.Entry(controls, width=12)
        end_entry.pack(side="left", padx=3)
        end_entry.insert(0, "YYYY-MM-DD")

        chart_status = tk.Label(
            chart_tab,
            text="Preparing cash-flow charts...",
            bg="white",
            fg="#627d98",
            font=("Segoe UI", 9)
        )
        chart_status.pack(anchor="w", pady=(0, 6))

        figure = Figure(figsize=(10, 7.2), dpi=85)
        chart_canvas = FigureCanvasTkAgg(figure, master=chart_tab)
        chart_canvas.get_tk_widget().pack(fill="both", expand=True)

        def render_cash_flow_charts():
            from collections import defaultdict

            selected = range_var.get()
            today = datetime.now().date()
            start_date = None
            end_date = None

            if selected == "Custom range":
                try:
                    start_date = datetime.strptime(
                        start_entry.get().strip(), "%Y-%m-%d"
                    ).date()
                    end_date = datetime.strptime(
                        end_entry.get().strip(), "%Y-%m-%d"
                    ).date()
                except ValueError:
                    messagebox.showwarning(
                        "Invalid dates",
                        "Enter both dates in YYYY-MM-DD format."
                    )
                    return

                if start_date > end_date:
                    messagebox.showwarning(
                        "Invalid date range",
                        "The start date cannot be after the end date."
                    )
                    return

            elif selected in ("Last 7 days", "Last 30 days", "Last 90 days"):
                days = {
                    "Last 7 days": 7,
                    "Last 30 days": 30,
                    "Last 90 days": 90
                }[selected]
                start_date = today - timedelta(days=days - 1)
                end_date = today

            daily_data = defaultdict(
                lambda: {"received": 0.0, "spent": 0.0}
            )
            weekly_data = defaultdict(
                lambda: {"received": 0.0, "spent": 0.0}
            )
            monthly_data = defaultdict(
                lambda: {"received": 0.0, "spent": 0.0}
            )

            included_count = 0

            for item in self.transactions:
                raw_date = item.get("transaction_date")
                if not raw_date:
                    continue

                try:
                    transaction_date = datetime.fromisoformat(
                        str(raw_date).replace("Z", "+00:00")
                    ).date()
                except (ValueError, TypeError):
                    continue

                if start_date and transaction_date < start_date:
                    continue
                if end_date and transaction_date > end_date:
                    continue

                kind = classify(
                    item.get("message"),
                    item.get("transaction_type")
                )

                if kind not in received_types and kind not in spent_types:
                    continue

                try:
                    amount = float(item.get("amount") or 0)
                except (ValueError, TypeError):
                    amount = 0.0

                day_key = transaction_date.isoformat()
                iso = transaction_date.isocalendar()
                week_key = f"{iso.year}-W{iso.week:02d}"
                month_key = transaction_date.strftime("%Y-%m")

                if kind in received_types:
                    daily_data[day_key]["received"] += amount
                    weekly_data[week_key]["received"] += amount
                    monthly_data[month_key]["received"] += amount
                else:
                    daily_data[day_key]["spent"] += amount
                    weekly_data[week_key]["spent"] += amount
                    monthly_data[month_key]["spent"] += amount

                included_count += 1

            figure.clear()

            if included_count == 0:
                axis = figure.add_subplot(111)
                axis.axis("off")
                axis.text(
                    0.5, 0.5,
                    "No dated cash-flow transactions found in this range.",
                    ha="center",
                    va="center",
                    fontsize=12,
                    color="#627d98"
                )
                chart_status.config(
                    text="No matching cash-flow transactions."
                )
                figure.tight_layout()
                chart_canvas.draw()
                return

            axes = [
                figure.add_subplot(311),
                figure.add_subplot(312),
                figure.add_subplot(313)
            ]

            def draw_period(axis, records, title, limit):
                keys = sorted(records.keys())[-limit:]
                positions = list(range(len(keys)))

                received_values = [
                    records[key]["received"] for key in keys
                ]
                spent_values = [
                    records[key]["spent"] for key in keys
                ]
                net_values = [
                    received_values[i] - spent_values[i]
                    for i in range(len(keys))
                ]

                width = 0.36

                axis.bar(
                    [p - width / 2 for p in positions],
                    received_values,
                    width=width,
                    label="Received",
                    color="#2f855a"
                )
                axis.bar(
                    [p + width / 2 for p in positions],
                    spent_values,
                    width=width,
                    label="Spent",
                    color="#c53030"
                )
                axis.plot(
                    positions,
                    net_values,
                    marker="o",
                    linewidth=1.8,
                    label="Net cash flow",
                    color="#2b6cb0"
                )

                axis.set_title(
                    title,
                    loc="left",
                    fontsize=10,
                    fontweight="bold"
                )
                axis.set_xticks(positions)
                axis.set_xticklabels(
                    keys,
                    rotation=35,
                    ha="right",
                    fontsize=8
                )
                axis.set_ylabel("KES")
                axis.grid(axis="y", alpha=0.2)
                axis.legend(loc="upper left", fontsize=8, ncol=3)

            draw_period(
                axes[0], daily_data, "DAILY CASH FLOW", 31
            )
            draw_period(
                axes[1], weekly_data, "WEEKLY CASH FLOW", 12
            )
            draw_period(
                axes[2], monthly_data, "MONTHLY CASH FLOW", 12
            )

            chart_status.config(
                text=f"Showing {included_count} dated cash-flow transactions."
            )

            figure.tight_layout(pad=2.2)
            chart_canvas.draw()

        def apply_date_filter():
            render_cash_flow_charts()

        ttk.Button(
            controls,
            text="Apply Filter",
            command=apply_date_filter
        ).pack(side="left", padx=8)

        tk.Label(
            chart_tab,
            text=(
                "Custom dates use YYYY-MM-DD. "
                "Net cash flow = received minus spent. "
                "Only genuine transaction dates are included."
            ),
            bg="white",
            fg="#627d98",
            font=("Segoe UI", 9, "italic")
        ).pack(anchor="w", pady=(6, 0))

        render_cash_flow_charts()



    def show_financial_charts(self):
        if not self.transactions:
            messagebox.showinfo("Financial Charts", "No transactions available.")
            return

        categories = {}
        received = 0.0
        spent = 0.0

        for item in self.transactions:
            amount = float(item.get("amount") or 0)
            kind = classify(
                item.get("message"),
                item.get("transaction_type")
            )

            categories[kind] = categories.get(kind, 0) + amount

            if kind in ("RECEIVED", "DEPOSIT"):
                received += amount
            elif kind in (
                "SENT", "WITHDRAWAL", "PAYBILL",
                "BUY_GOODS", "AIRTIME"
            ):
                spent += amount

        window = tk.Toplevel(self.root)
        window.title("M-PESA Financial Charts")
        window.geometry("1100x800")
        window.configure(bg="#f1f5f9")

        header = tk.Frame(window, bg="#102a43", height=75)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="FINANCIAL VISUAL REPORT",
            font=("Segoe UI", 19, "bold"),
            bg="#102a43",
            fg="white"
        ).pack(pady=18)

        chart_area = tk.Frame(window, bg="#f1f5f9")
        chart_area.pack(fill="both", expand=True, padx=15, pady=15)

        category_frame = tk.LabelFrame(
            chart_area,
            text="TRANSACTION VALUE BY CATEGORY",
            font=("Segoe UI", 11, "bold"),
            bg="white",
            fg="#102a43"
        )
        category_frame.pack(fill="both", expand=True, pady=8)

        category_fig = Figure(figsize=(9, 3.2), dpi=100)
        category_ax = category_fig.add_subplot(111)

        names = list(categories.keys())
        values = list(categories.values())

        category_ax.barh(names, values)
        category_ax.set_xlabel("Amount (KES)")
        category_ax.set_title("Transaction Category Breakdown")
        category_ax.grid(axis="x", alpha=0.25)
        category_fig.tight_layout()

        category_canvas = FigureCanvasTkAgg(
            category_fig, master=category_frame
        )
        category_canvas.draw()
        category_canvas.get_tk_widget().pack(
            fill="both", expand=True, padx=8, pady=8
        )

        cashflow_frame = tk.LabelFrame(
            chart_area,
            text="INCOME VERSUS EXPENDITURE",
            font=("Segoe UI", 11, "bold"),
            bg="white",
            fg="#102a43"
        )
        cashflow_frame.pack(fill="both", expand=True, pady=8)

        cashflow_fig = Figure(figsize=(9, 3.0), dpi=100)
        cashflow_ax = cashflow_fig.add_subplot(111)

        cashflow_ax.bar(
            ["Money Received", "Money Spent"],
            [received, spent]
        )
        cashflow_ax.set_ylabel("Amount (KES)")
        cashflow_ax.set_title("Cash Flow Comparison")
        cashflow_ax.grid(axis="y", alpha=0.25)
        cashflow_fig.tight_layout()

        cashflow_canvas = FigureCanvasTkAgg(
            cashflow_fig, master=cashflow_frame
        )
        cashflow_canvas.draw()
        cashflow_canvas.get_tk_widget().pack(
            fill="both", expand=True, padx=8, pady=8
        )

        tk.Label(
            window,
            text=(
                f"RECEIVED: KES {received:,.2f}     "
                f"SPENT: KES {spent:,.2f}     "
                f"NET: KES {received-spent:,.2f}"
            ),
            font=("Segoe UI", 11, "bold"),
            bg="#102a43",
            fg="white",
            pady=12
        ).pack(fill="x")

    def export_pdf_report(self):
        if not self.transactions:
            messagebox.showinfo(
                "PDF Report",
                "There are no transactions to include in the report."
            )
            return

        destination = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF documents", "*.pdf")],
            initialfile="mpesa_financial_report.pdf"
        )

        if not destination:
            return

        try:
            records = []
            categories = {}
            daily = {}
            received = 0.0
            spent = 0.0
            costs = 0.0
            total = 0.0

            for item in self.transactions:
                amount = float(item.get("amount") or 0)
                cost = float(item.get("transaction_cost") or 0)

                kind = classify(
                    item.get("message"),
                    item.get("transaction_type")
                )

                date_value = (
                    item.get("transaction_date")
                    or item.get("created_at")
                )
                date_text = local_time(
                    item.get("transaction_date"),
                    item.get("created_at")
                )
                day = str(date_value)[:10] if date_value else "Unknown"

                person = (
                    item.get("recipient")
                    or item.get("phone_number")
                    or "Not identified"
                )

                records.append({
                    "reference": item.get("transaction_code") or "N/A",
                    "type": kind,
                    "amount": amount,
                    "person": person,
                    "date": date_text
                })

                categories[kind] = categories.get(kind, 0) + amount
                total += amount
                costs += cost

                if day != "Unknown":
                    daily[day] = daily.get(day, 0) + amount

                if kind in ("RECEIVED", "DEPOSIT"):
                    received += amount
                elif kind in (
                    "SENT", "WITHDRAWAL", "PAYBILL",
                    "BUY_GOODS", "AIRTIME"
                ):
                    spent += amount

            average = total / len(records) if records else 0
            largest = max(
                records,
                key=lambda record: record["amount"],
                default=None
            )

            latest_balance = next(
                (
                    item.get("account_balance")
                    for item in self.transactions
                    if item.get("account_balance") is not None
                ),
                None
            )

            document = SimpleDocTemplate(
                destination,
                pagesize=landscape(letter),
                rightMargin=35,
                leftMargin=35,
                topMargin=35,
                bottomMargin=35
            )

            styles = getSampleStyleSheet()
            story = []

            title_style = ParagraphStyle(
                "ReportTitle",
                parent=styles["Title"],
                textColor=colors.HexColor("#102a43"),
                fontSize=22,
                spaceAfter=8
            )

            story.append(Paragraph(
                "M-PESA FINANCIAL ANALYTICS REPORT",
                title_style
            ))
            story.append(Paragraph(
                "Personal transaction archive and financial overview",
                styles["Normal"]
            ))
            story.append(Paragraph(
                "Generated: " + datetime.now().strftime("%d %B %Y, %H:%M"),
                styles["Normal"]
            ))
            story.append(Spacer(1, 18))

            story.append(Paragraph(
                "1. FINANCIAL OVERVIEW",
                styles["Heading2"]
            ))

            overview = [
                ["Metric", "Value", "Metric", "Value"],
                ["Total transactions", str(len(records)),
                 "Total transaction value", f"KES {total:,.2f}"],
                ["Money received", f"KES {received:,.2f}",
                 "Money spent", f"KES {spent:,.2f}"],
                ["Net cash flow", f"KES {received-spent:,.2f}",
                 "Transaction costs", f"KES {costs:,.2f}"],
                ["Average transaction", f"KES {average:,.2f}",
                 "Largest transaction",
                 f"KES {largest['amount']:,.2f}" if largest else "N/A"],
                ["Latest recorded balance",
                 f"KES {float(latest_balance):,.2f}"
                 if latest_balance is not None else "Not recorded yet",
                 "Unrecorded balances", "Not estimated"]
            ]

            table = Table(
                overview,
                colWidths=[145, 145, 145, 145]
            )
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#102a43")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f1f5f9")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE")
            ]))
            story.append(table)
            story.append(Spacer(1, 18))

            story.append(Paragraph(
                "2. TRANSACTION CATEGORY BREAKDOWN",
                styles["Heading2"]
            ))

            category_rows = [["Category", "Total Value (KES)", "Transactions"]]
            for kind, value in sorted(categories.items()):
                count = sum(1 for record in records if record["type"] == kind)
                category_rows.append([kind, f"{value:,.2f}", str(count)])

            category_table = Table(
                category_rows,
                colWidths=[200, 200, 150]
            )
            category_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 7)
            ]))
            story.append(category_table)
            story.append(Spacer(1, 18))

            # Create a category chart for the PDF.
            category_figure = Figure(figsize=(8, 2.5), dpi=110)
            category_axis = category_figure.add_subplot(111)
            category_axis.barh(
                list(categories.keys()),
                list(categories.values())
            )
            category_axis.set_title("Transaction Value by Category")
            category_axis.set_xlabel("KES")
            category_axis.grid(axis="x", alpha=0.25)
            category_figure.tight_layout()

            category_image = BytesIO()
            category_figure.savefig(
                category_image, format="png", dpi=120
            )
            category_image.seek(0)

            story.append(Paragraph(
                "3. VISUAL FINANCIAL ANALYSIS",
                styles["Heading2"]
            ))
            story.append(PDFImage(
                category_image, width=6.8*inch, height=2.2*inch
            ))
            story.append(Spacer(1, 12))

            cashflow_figure = Figure(figsize=(8, 2.5), dpi=110)
            cashflow_axis = cashflow_figure.add_subplot(111)
            cashflow_axis.bar(
                ["Money Received", "Money Spent"],
                [received, spent]
            )
            cashflow_axis.set_title("Income Versus Expenditure")
            cashflow_axis.set_ylabel("KES")
            cashflow_axis.grid(axis="y", alpha=0.25)
            cashflow_figure.tight_layout()

            cashflow_image = BytesIO()
            cashflow_figure.savefig(
                cashflow_image, format="png", dpi=120
            )
            cashflow_image.seek(0)

            story.append(PDFImage(
                cashflow_image, width=6.8*inch, height=2.2*inch
            ))
            story.append(Spacer(1, 18))

            story.append(Paragraph(
                "4. DAILY TRANSACTION ACTIVITY",
                styles["Heading2"]
            ))

            if daily:
                daily_rows = [["Date", "Total transaction value (KES)"]]
                for day, value in sorted(daily.items()):
                    daily_rows.append([day, f"{value:,.2f}"])

                daily_table = Table(
                    daily_rows,
                    colWidths=[200, 250]
                )
                daily_table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#102a43")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 7)
                ]))
                story.append(daily_table)
            else:
                story.append(Paragraph(
                    "Transaction dates are not available.",
                    styles["Normal"]
                ))

            story.append(Spacer(1, 18))
            story.append(Paragraph(
                "5. TOP FIVE TRANSACTIONS",
                styles["Heading2"]
            ))

            top_rows = [[
                "Reference", "Type", "Amount (KES)",
                "Sender/Recipient", "Date and Time"
            ]]

            for record in sorted(
                records,
                key=lambda record: record["amount"],
                reverse=True
            )[:5]:
                top_rows.append([
                    record["reference"],
                    record["type"],
                    f"{record['amount']:,.2f}",
                    str(record["person"])[:35],
                    str(record["date"])[:25]
                ])

            top_table = Table(
                top_rows,
                colWidths=[90, 90, 95, 180, 140],
                repeatRows=1
            )
            top_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 7),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE")
            ]))
            story.append(top_table)
            story.append(Spacer(1, 20))

            story.append(Paragraph(
                "This report was generated from the locally stored transaction "
                "records in M-PESA Analytics Pro. It is a personal record and "
                "not an official Safaricom statement.",
                styles["Italic"]
            ))

            document.build(story)

            messagebox.showinfo(
                "PDF Export Successful",
                f"Financial report saved successfully:\n{destination}"
            )

        except Exception as error:
            messagebox.showerror(
                "PDF Export Error",
                str(error)
            )

    def export_excel(self):
        if not self.transactions:
            messagebox.showinfo("Export", "There are no transactions to export.")
            return

        destination = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel Workbook", "*.xlsx")],
            initialfile="mpesa_financial_report.xlsx"
        )

        if not destination:
            return

        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment
            from openpyxl.worksheet.table import Table, TableStyleInfo

            workbook = Workbook()

            # TRANSACTIONS SHEET
            ws = workbook.active
            ws.title = "Transactions"

            ws["A1"] = "M-PESA ANALYTICS PRO"
            ws["A1"].font = Font(size=18, bold=True, color="FFFFFF")
            ws["A1"].fill = PatternFill("solid", fgColor="17365D")
            ws.merge_cells("A1:H1")

            ws["A2"] = "Transaction Records"
            ws["A2"].font = Font(size=12, bold=True)

            headers = [
                "Reference", "Type", "Amount KES",
                "Transaction Cost KES", "Account Balance KES",
                "Sender/Recipient", "Date and Time EAT", "Original SMS"
            ]

            for col, heading in enumerate(headers, 1):
                cell = ws.cell(row=4, column=col, value=heading)
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="1F4E78")
                cell.alignment = Alignment(horizontal="center")

            for row, item in enumerate(self.transactions, 5):
                ws.append([]) if ws.max_row < row - 1 else None
                values = [
                    item.get("transaction_code"),
                    classify(item.get("message", ""), item.get("transaction_type")),
                    item.get("amount"),
                    item.get("transaction_cost"),
                    item.get("account_balance"),
                    item.get("recipient") or item.get("phone_number"),
                    local_time(item.get("transaction_date"), item.get("created_at")),
                    item.get("message")
                ]

                for col, value in enumerate(values, 1):
                    ws.cell(row=row, column=col, value=value)

            last_row = 4 + len(self.transactions)
            table = Table(displayName="TransactionRecords", ref=f"A4:H{last_row}")
            table.tableStyleInfo = TableStyleInfo(
                name="TableStyleMedium2",
                showFirstColumn=False,
                showLastColumn=False,
                showRowStripes=True,
                showColumnStripes=False
            )
            ws.add_table(table)
            ws.freeze_panes = "A5"
            ws.auto_filter.ref = f"A4:H{last_row}"

            widths = [20, 18, 18, 24, 24, 25, 25, 55]
            for col, width in enumerate(widths, 1):
                ws.column_dimensions[chr(64 + col)].width = width

            for row in range(5, last_row + 1):
                for col in (3, 4, 5):
                    ws.cell(row=row, column=col).number_format = '"KES" #,##0.00'

            # CALCULATE FINANCIAL TOTALS
            received = 0.0
            spent = 0.0
            total_value = 0.0
            amounts = []
            categories = {}

            spending_types = {
                "SENT", "WITHDRAWAL", "PAYBILL",
                "BUY_GOODS", "AIRTIME"
            }

            for item in self.transactions:
                amount = float(item.get("amount") or 0)
                transaction_type = classify(
                    item.get("message", ""),
                    item.get("transaction_type")
                )

                total_value += amount
                amounts.append(amount)

                if transaction_type in ("RECEIVED", "DEPOSIT"):
                    received += amount
                elif transaction_type in spending_types:
                    spent += amount

                if transaction_type not in categories:
                    categories[transaction_type] = {"count": 0, "total": 0.0}

                categories[transaction_type]["count"] += 1
                categories[transaction_type]["total"] += amount

            # FINANCIAL SUMMARY SHEET
            summary = workbook.create_sheet("Financial Summary")
            summary["A1"] = "FINANCIAL SUMMARY"
            summary["A1"].font = Font(size=18, bold=True, color="FFFFFF")
            summary["A1"].fill = PatternFill("solid", fgColor="17365D")
            summary.merge_cells("A1:B1")

            summary_data = [
                ("Metric", "Value"),
                ("Total Transactions", len(self.transactions)),
                ("Total Transaction Value (KES)", total_value),
                ("Money Received (KES)", received),
                ("Money Spent (KES)", spent),
                ("Net Cash Flow (KES)", received - spent),
                ("Average Transaction (KES)", total_value / len(amounts)),
                ("Largest Transaction (KES)", max(amounts))
            ]

            for row in summary_data:
                summary.append(row)

            for cell in summary[2]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="1F4E78")

            for row in range(3, 10):
                summary.cell(row=row, column=2).number_format = '"KES" #,##0.00'

            summary.column_dimensions["A"].width = 38
            summary.column_dimensions["B"].width = 25
            summary.freeze_panes = "A3"

            # CATEGORY BREAKDOWN SHEET
            categories_ws = workbook.create_sheet("Category Breakdown")
            categories_ws["A1"] = "TRANSACTION CATEGORY BREAKDOWN"
            categories_ws["A1"].font = Font(size=16, bold=True, color="FFFFFF")
            categories_ws["A1"].fill = PatternFill("solid", fgColor="17365D")
            categories_ws.merge_cells("A1:C1")

            categories_ws.append(["Category", "Transaction Count", "Total Value KES"])

            for cell in categories_ws[2]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="1F4E78")

            for category, details in sorted(categories.items()):
                categories_ws.append([
                    category,
                    details["count"],
                    details["total"]
                ])

            category_last = categories_ws.max_row
            category_table = Table(
                displayName="CategoryBreakdown",
                ref=f"A2:C{category_last}"
            )
            category_table.tableStyleInfo = TableStyleInfo(
                name="TableStyleMedium2",
                showRowStripes=True
            )
            categories_ws.add_table(category_table)
            categories_ws.freeze_panes = "A3"
            categories_ws.column_dimensions["A"].width = 25
            categories_ws.column_dimensions["B"].width = 22
            categories_ws.column_dimensions["C"].width = 25

            for row in range(3, category_last + 1):
                categories_ws.cell(row=row, column=3).number_format = '"KES" #,##0.00'

            workbook.save(destination)

            messagebox.showinfo(
                "Export successful",
                f"Excel financial report saved to:\n{destination}"
            )

        except Exception as error:
            messagebox.showerror("Excel Export Error", str(error))

    def export_csv(self):
        if not self.transactions:
            messagebox.showinfo("Export", "There are no transactions to export.")
            return

        destination = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="mpesa_transactions.csv"
        )

        if not destination:
            return

        try:
            with open(destination, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                writer.writerow([
                    "Reference",
                    "Type",
                    "Amount KES",
                    "Transaction Cost KES",
                    "Account Balance KES",
                    "Sender/Recipient",
                    "Date and Time EAT",
                    "Original SMS"
                ])

                for item in self.transactions:
                    writer.writerow([
                        item["transaction_code"],
                        classify(item["message"], item.get("transaction_type")),
                        item["amount"],
                        item.get("transaction_cost"),
                        item.get("account_balance"),
                        item["recipient"] or item["phone_number"],
                        local_time(item["transaction_date"], item["created_at"]),
                        item["message"]
                    ])

            messagebox.showinfo("Export successful", f"Saved to:\n{destination}")
        except Exception as error:
            messagebox.showerror("Export error", str(error))

if __name__ == "__main__":
    window = tk.Tk()
    application = MpesaApp(window)
    window.mainloop()
