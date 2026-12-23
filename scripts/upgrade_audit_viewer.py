from pathlib import Path
import shutil

path = Path("app/desktop_app.py")
source = path.read_text(encoding="utf-8")

backup = Path("app/desktop_app_before_audit_viewer.py")
shutil.copy2(path, backup)

button_anchor = '''        ).pack(side="left", padx=5)

        backup_bar = tk.Frame(body, bg="#f3f6fb")
'''

button_replacement = '''        ).pack(side="left", padx=5)

        ttk.Button(
            dashboard_bar,
            text="Transaction Audit History",
            command=self.show_audit_history
        ).pack(side="left", padx=5)

        backup_bar = tk.Frame(body, bg="#f3f6fb")
'''

if button_anchor not in source:
    raise SystemExit("Could not find dashboard button location. No changes made.")

if "def show_audit_history(self):" in source:
    raise SystemExit("Audit viewer already exists. No changes made.")

source = source.replace(button_anchor, button_replacement, 1)

method = '''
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
                    f"AUDIT RECORD: {record['id']}\\n"
                    f"TRANSACTION ID: {record['transaction_id']}\\n"
                    f"ACTION: {record['action']}\\n"
                    f"DATE AND TIME: {record['changed_at']}\\n\\n"
                    f"{'=' * 65}\\n"
                    "PREVIOUS DATA\\n"
                    f"{'=' * 65}\\n"
                    f"{json.dumps(old_data, indent=4, ensure_ascii=False, default=str)}\\n\\n"
                    f"{'=' * 65}\\n"
                    "UPDATED DATA\\n"
                    f"{'=' * 65}\\n"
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

'''

anchor = "    def show_transaction_details(self, event=None):"
if anchor not in source:
    raise SystemExit("Could not find transaction details method. No changes made.")

source = source.replace(anchor, method + anchor, 1)

path.write_text(source, encoding="utf-8")
print("Transaction Audit History viewer installed.")
print("Backup created:", backup)
