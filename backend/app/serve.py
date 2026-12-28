"""Run the whole backend as one program: the API, the live feed and the built dashboard.

The desktop app starts this, packaged as dashboard-backend.exe. To run it by hand (from the
backend folder): python -m app.serve
"""

import multiprocessing
import os
import sys
import threading
import time
from pathlib import Path

HOST = "127.0.0.1"
PORT = 8000
# Tauri's identifier: same data folder
APP_ID = "com.mnoorzai21.daytradingdashboard"


def bundled_frontend() -> Path | None:
    """The dashboard packed inside the program by PyInstaller, or None when not packaged."""
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle is None:
        return None
    dist = Path(bundle) / "frontend_dist"
    return dist if (dist / "index.html").exists() else None


def app_data_dir() -> Path:
    """This user's folder for the app's data, like Tauri's app_data_dir()."""
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home())) / APP_ID
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_ID
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / APP_ID


def wait_for_exit(pid: int) -> None:
    """Return once process `pid` has ended (at once if it's already gone)."""
    if sys.platform == "win32":
        import ctypes

        synchronize, infinite = 0x00100000, 0xFFFFFFFF
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(synchronize, False, pid)
        if not handle:
            return  # already gone
        kernel32.WaitForSingleObject(handle, infinite)
        kernel32.CloseHandle(handle)
        return
    while True:
        try:
            # signal 0 only checks the process exists (not on Windows!)
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        except PermissionError:
            pass  # exists, owned by someone else
        time.sleep(1)


def stop_with(pid: int) -> None:
    """Stop this program when the desktop app (process `pid`) ends, however it ends."""

    def wait_then_exit() -> None:
        wait_for_exit(pid)
        os._exit(0)

    threading.Thread(target=wait_then_exit,
                     name="desktop-app-watch", daemon=True).start()


def use_bundled_certificates() -> None:
    """Point Python's secure connections at certifi's trusted certificates.

    On macOS, the python.org Python inside the packaged app doesn't read the system's
    certificates, so Schwab's stream and Alpaca news failed with CERTIFICATE_VERIFY_FAILED.
    """
    import certifi

    os.environ.setdefault("SSL_CERT_FILE", certifi.where())


def use_utf8_output() -> None:
    """Write output as UTF-8, whatever the console or pipe would use.

    In the packaged app on Windows, output goes to a pipe in the old cp1252 encoding, and the
    Schwab login's messages (box-drawing characters) failed with "'charmap' codec can't encode".
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def main() -> None:
    # The Schwab login runs a helper process; in the packaged program, without this, that
    # process would start a second copy of the server instead.
    multiprocessing.freeze_support()

    # Started by the desktop app: end together with it, even if it's killed or crashes
    parent = os.environ.get("DASHBOARD_PARENT_PID", "")
    if parent.isdigit():
        stop_with(int(parent))

    dist = bundled_frontend()
    if dist is not None:  # packaged: serve the dashboard, keep data in the user's folder
        use_utf8_output()
        # trusted certificates for Schwab's stream and Alpaca news (needed on macOS)
        use_bundled_certificates()
        # always the copy packed inside this program
        os.environ["FRONTEND_DIST"] = str(dist)
        os.environ.setdefault("DASHBOARD_HOME", str(app_data_dir()))
        # keys from the Credential Manager / Keychain
        os.environ["DASHBOARD_USE_KEYRING"] = "1"

    # Imported only now: the settings read the environment set above
    import uvicorn

    from app.main import app

    uvicorn.run(app, host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    main()
