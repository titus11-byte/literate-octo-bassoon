import subprocess
from pathlib import Path


HELPER = (
    Path(__file__).resolve().parent.parent
    / "windows_hello"
    / "bin"
    / "Debug"
    / "net11.0-windows10.0.22000.0"
    / "windows_hello.exe"
)


def _run(operation, email, input_text=None, window_handle=None):
    if not HELPER.is_file():
        raise FileNotFoundError(
            f"Windows Hello helper executable was not found: {HELPER}"
        )

    address = (email or "").strip().lower()
    if not address:
        raise ValueError("Enter the account email address.")

    command = [str(HELPER), operation, address]

    if window_handle is not None:
        command.append(str(int(window_handle)))

    try:
        result = subprocess.run(
            command,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=120,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            "Windows Hello verification timed out. Try again."
        ) from exc
    except OSError as exc:
        raise RuntimeError(
            f"Could not start Windows Hello: {exc}"
        ) from exc

    if result.returncode != 0:
        error = result.stderr.strip() or "Windows Hello operation failed."
        raise RuntimeError(error)

    return result.stdout.strip()


def save_refresh_token(email, refresh_token):
    if not refresh_token:
        raise ValueError("No refresh token was provided.")

    result = _run("save", email, input_text=str(refresh_token))

    if result != "SAVED":
        raise RuntimeError("Windows did not confirm credential storage.")

    return True


def unlock_refresh_token(email, window_handle):
    output = _run(
        "unlock",
        email,
        window_handle=window_handle
    )

    lines = output.splitlines()

    if len(lines) < 2 or lines[0].strip() != "Verified":
        raise RuntimeError(
            "Windows Hello verification did not return a saved credential."
        )

    refresh_token = lines[1].strip()

    if not refresh_token:
        raise RuntimeError("No saved refresh token was returned.")

    return refresh_token


def delete_refresh_token(email):
    result = _run("delete", email)
    return result == "DELETED"
