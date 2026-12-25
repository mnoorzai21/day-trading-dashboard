"""Package the backend and the built dashboard into one program for the desktop app.

Build the frontend first (cd frontend; npm run build), then from the backend folder:
    python build_desktop.py

Makes dist/dashboard-backend(.exe) and copies it to desktop/src-tauri/binaries/ under the name
Tauri expects for a sidecar (with this computer's Rust target, e.g. ...-x86_64-pc-windows-msvc).
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import PyInstaller.__main__

BACKEND = Path(__file__).resolve().parent
ROOT = BACKEND.parent
FRONTEND_DIST = ROOT / "frontend" / "dist"
BINARIES = ROOT / "desktop" / "src-tauri" / "binaries"
NAME = "dashboard-backend"


def target_triple() -> str:
    """Rust's name for this computer, which Tauri adds to sidecar file names."""
    info = subprocess.run(
        ["rustc", "-vV"], capture_output=True, text=True, check=True).stdout
    for line in info.splitlines():
        if line.startswith("host:"):
            return line.split(":", 1)[1].strip()
    raise RuntimeError("rustc -vV printed no host line")


def main() -> None:
    if not (FRONTEND_DIST / "index.html").exists():
        sys.exit("Build the frontend first: cd frontend; npm run build")
    PyInstaller.__main__.run(
        [
            str(BACKEND / "app" / "serve.py"),
            "--name", NAME,
            "--onefile",
            "--noconfirm",
            "--clean",
            "--paths", str(BACKEND),
            "--add-data", f"{FRONTEND_DIST}{os.pathsep}frontend_dist",
            "--collect-submodules", "app",
            "--collect-data", "app",  # the SQL migrations
            "--collect-submodules", "uvicorn",
            "--collect-submodules", "websockets",
            "--collect-data", "tzdata",  # time zones (New York) on Windows
            # trusted certificates for secure connections (macOS)
            "--collect-data", "certifi",
            "--collect-submodules", "keyring",
            "--copy-metadata", "keyring",  # how keyring finds the Windows / macOS backends
            *(["--collect-submodules", "win32ctypes"]
              if sys.platform == "win32" else []),
            "--distpath", str(BACKEND / "dist"),
            "--workpath", str(BACKEND / "build"),
            "--specpath", str(BACKEND / "build"),
        ]
    )
    suffix = ".exe" if sys.platform == "win32" else ""
    BINARIES.mkdir(parents=True, exist_ok=True)
    target = BINARIES / f"{NAME}-{target_triple()}{suffix}"
    shutil.copy2(BACKEND / "dist" / f"{NAME}{suffix}", target)
    print(f"Packaged backend: {target}")


if __name__ == "__main__":
    main()
