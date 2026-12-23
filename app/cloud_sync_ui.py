import tkinter as tk
from tkinter import ttk, messagebox
import threading

from backend.cloud_sync import (
    api,
    local_transactions,
    upload_local_transactions
)
from backend.windows_hello import (
    save_refresh_token,
    unlock_refresh_token
)


def open_cloud_sync(parent):
    window = tk.Toplevel(parent)
    window.title("M-PESA Analytics Pro - Cloud Sync")
    window.geometry("600x540")
    window.minsize(500, 480)
    window.transient(parent)

    token = {"value": None}

    container = ttk.Frame(window, padding=22)
    container.pack(fill="both", expand=True)

    ttk.Label(
        container,
        text="Cloud Synchronization",
        font=("Segoe UI", 18, "bold")
    ).pack(anchor="w", pady=(0, 8))

    ttk.Label(
        container,
        text="Sign in to securely synchronize your transactions."
    ).pack(anchor="w", pady=(0, 18))

    ttk.Label(container, text="Account email").pack(anchor="w")
    email = ttk.Entry(container, width=48)
    email.pack(fill="x", pady=(4, 12))
    email.insert(0, "shikangatitus699@gmail.com")

    ttk.Label(container, text="Password").pack(anchor="w")
    password = ttk.Entry(container, width=48, show="*")
    password.pack(fill="x", pady=(4, 12))

    status = tk.StringVar(value="Not connected")
    ttk.Label(
        container,
        textvariable=status,
        foreground="#245b91",
        wraplength=520
    ).pack(anchor="w", pady=12)

    local_count = tk.StringVar()
    try:
        local_count.set(
            f"Local transactions available: {len(local_transactions())}"
        )
    except Exception as exc:
        local_count.set(f"Local database unavailable: {exc}")

    ttk.Label(container, textvariable=local_count).pack(anchor="w", pady=8)

    buttons = ttk.Frame(container)
    buttons.pack(fill="x", pady=12)

    def set_busy(busy):
        state = "disabled" if busy else "normal"

        login_button.config(state=state)
        register_button.config(state=state)
        hello_button.config(state=state)

        sync_button.config(
            state="normal" if not busy and token["value"] else "disabled"
        )

    def login_success(access, warning=None):
        token["value"] = access
        password.delete(0, "end")

        if warning:
            status.set(
                "Connected. Windows Hello could not save or update the "
                "secure sign-in credential."
            )
            messagebox.showwarning(
                "Windows Hello credential",
                warning + "\n\nYou can still use password sign-in."
            )
        else:
            status.set(
                "Connected. You can now synchronize transactions."
            )

        set_busy(False)

    def login_failure(error):
        status.set("Login failed.")
        set_busy(False)
        messagebox.showerror("Cloud login failed", error)

    def do_login():
        address = email.get().strip().lower()
        secret = password.get()

        if not address or not secret:
            messagebox.showwarning(
                "Login required", "Enter your email and password."
            )
            return

        set_busy(True)
        status.set("Connecting to your account...")

        def worker():
            try:
                result = api(
                    "POST",
                    "/auth/login",
                    data={"email": address, "password": secret}
                )

                access = (
                    result.get("access_token")
                    if isinstance(result, dict) else None
                )
                refresh = (
                    result.get("refresh_token")
                    if isinstance(result, dict) else None
                )

                if not access:
                    raise RuntimeError(
                        "Login did not return an access token."
                    )

                warning = None

                if refresh:
                    try:
                        save_refresh_token(address, refresh)
                    except Exception:
                        warning = (
                            "Your password login succeeded, but Windows "
                            "could not save the Windows Hello credential. "
                            "Check Windows Hello availability and try again."
                        )

                window.after(
                    0,
                    lambda a=access, w=warning: login_success(a, w)
                )

            except Exception as exc:
                error_message = str(exc)
                window.after(
                    0,
                    lambda message=error_message: login_failure(message)
                )

        threading.Thread(target=worker, daemon=True).start()

    def do_hello_login():
        address = email.get().strip().lower()

        if not address:
            messagebox.showwarning(
                "Email required",
                "Enter the email address associated with your cloud account."
            )
            return

        try:
            window_handle = window.winfo_id()
        except Exception as exc:
            messagebox.showerror(
                "Windows Hello",
                f"Could not identify the login window: {exc}"
            )
            return

        set_busy(True)
        status.set("Waiting for Windows Hello verification...")

        def worker():
            try:
                refresh = unlock_refresh_token(
                    address,
                    window_handle
                )

                result = api(
                    "POST",
                    "/auth/refresh",
                    data={"refresh_token": refresh}
                )

                access = (
                    result.get("access_token")
                    if isinstance(result, dict) else None
                )
                rotated_refresh = (
                    result.get("refresh_token")
                    if isinstance(result, dict) else None
                )

                if not access:
                    raise RuntimeError(
                        "The cloud service did not return a new access token. "
                        "Please use password sign-in."
                    )

                warning = None

                if rotated_refresh:
                    try:
                        save_refresh_token(address, rotated_refresh)
                    except Exception:
                        warning = (
                            "You are signed in, but Windows could not update "
                            "the saved refresh credential. Use password "
                            "sign-in next time if Windows Hello fails."
                        )

                window.after(
                    0,
                    lambda a=access, w=warning: login_success(a, w)
                )

            except Exception as exc:
                error_message = str(exc)
                window.after(
                    0,
                    lambda message=error_message: login_failure(message)
                )

        threading.Thread(target=worker, daemon=True).start()

    def register_success(result):
        access = (
            result.get("access_token")
            if isinstance(result, dict) else None
        )

        if access:
            login_success(access)
            messagebox.showinfo(
                "Account created",
                "Your cloud account was created and connected successfully."
            )
        else:
            set_busy(False)
            password.delete(0, "end")
            status.set(
                "Registration submitted. Email confirmation may be required."
            )
            messagebox.showinfo(
                "Check your email",
                "Your registration was submitted. If email confirmation "
                "is enabled, open your inbox, confirm your email address, "
                "then return here and sign in."
            )

    def register_failure(error):
        set_busy(False)
        status.set("Registration failed.")
        messagebox.showerror("Cloud registration failed", error)

    def do_register():
        address = email.get().strip()
        secret = password.get()

        if not address or not secret:
            messagebox.showwarning(
                "Registration required",
                "Enter your email address and choose a password."
            )
            return

        if len(secret) < 8:
            messagebox.showwarning(
                "Password too short",
                "Choose a password containing at least 8 characters."
            )
            return

        if len(secret) > 128:
            messagebox.showwarning(
                "Password too long",
                "Your password must not exceed 128 characters."
            )
            return

        set_busy(True)
        status.set("Creating your secure cloud account...")

        def worker():
            try:
                result = api(
                    "POST",
                    "/auth/register",
                    data={"email": address, "password": secret}
                )

                window.after(
                    0,
                    lambda response=result: register_success(response)
                )

            except Exception as exc:
                error_message = str(exc)
                window.after(
                    0,
                    lambda message=error_message: register_failure(message)
                )

        threading.Thread(target=worker, daemon=True).start()

    def sync_success(result):
        set_busy(False)

        summary = (
            f"Downloaded: {result.get('downloaded', 0)}\n"
            f"Uploaded: {result.get('uploaded', 0)}\n"
            f"Already on cloud: {result.get('already_on_cloud', 0)}\n"
            f"Failed: {result.get('failed', 0)}"
        )

        status.set("Synchronization finished.")

        errors = result.get("errors", [])
        if errors:
            summary += "\n\nErrors:\n" + "\n".join(errors[:5])

        messagebox.showinfo("Synchronization results", summary)

    def sync_failure(error):
        set_busy(False)
        status.set("Synchronization failed.")
        messagebox.showerror("Cloud synchronization", error)

    def do_sync():
        if not token["value"]:
            return

        set_busy(True)
        status.set("Synchronizing local and cloud transactions...")

        def worker():
            try:
                result = upload_local_transactions(token["value"])
                window.after(
                    0,
                    lambda response=result: sync_success(response)
                )
            except Exception as exc:
                error_message = str(exc)
                window.after(
                    0,
                    lambda message=error_message: sync_failure(message)
                )

        threading.Thread(target=worker, daemon=True).start()

    login_button = ttk.Button(
        buttons,
        text="Sign In",
        command=do_login
    )
    login_button.grid(row=0, column=0, padx=4, pady=5, sticky="ew")

    register_button = ttk.Button(
        buttons,
        text="Create Cloud Account",
        command=do_register
    )
    register_button.grid(row=0, column=1, padx=4, pady=5, sticky="ew")

    hello_button = ttk.Button(
        buttons,
        text="Sign In with Windows Hello",
        command=do_hello_login
    )
    hello_button.grid(row=1, column=0, padx=4, pady=5, sticky="ew")

    sync_button = ttk.Button(
        buttons,
        text="Synchronize Transactions",
        command=do_sync,
        state="disabled"
    )
    sync_button.grid(row=1, column=1, padx=4, pady=5, sticky="ew")

    buttons.columnconfigure(0, weight=1)
    buttons.columnconfigure(1, weight=1)

    ttk.Label(
        container,
        text=(
            "Your local database is retained. Synchronization occurs only "
            "when you select Synchronize Transactions."
        ),
        wraplength=520
    ).pack(anchor="w", pady=12)
