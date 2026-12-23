"""Run the whole backend as one program: the API, the live feed and the built dashboard.

The desktop app starts this, packaged as dashboard-backend.exe. To run it by hand (from the
backend folder): python -m app.serve
"""

import multiprocessing
import os
import sys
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


def main() -> None:
    # The Schwab login runs a helper process; in the packaged program, without this, that
    # process would start a second copy of the server instead.
    multiprocessing.freeze_support()

    dist = bundled_frontend()
    if dist is not None:  # packaged: serve the dashboard, keep data in the user's folder
        os.environ.setdefault("FRONTEND_DIST", str(dist))
        os.environ.setdefault("DASHBOARD_HOME", str(app_data_dir()))

    # Imported only now: the settings read the environment set above
    import uvicorn

    from app.main import app

    uvicorn.run(app, host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    main()
