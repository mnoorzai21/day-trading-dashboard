import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from app import config
from app.serve import app_data_dir, bundled_frontend, use_bundled_certificates, wait_for_exit


def test_nothing_is_bundled_when_running_from_source() -> None:
    assert bundled_frontend() is None


def test_the_app_keeps_its_data_in_the_users_folder() -> None:
    assert app_data_dir().name == "com.mnoorzai21.daytradingdashboard"


def test_the_desktop_app_reads_keys_from_its_own_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("DASHBOARD_HOME", raising=False)
    assert config._env_files() == (config.ROOT_DIR / ".env",)

    monkeypatch.setenv("DASHBOARD_HOME", str(tmp_path))
    assert config._env_files() == (config.ROOT_DIR / ".env", tmp_path / ".env")


def test_waiting_for_an_ended_process_returns() -> None:
    finished = subprocess.Popen([sys.executable, "-c", "pass"])
    finished.wait()

    waiter = threading.Thread(target=wait_for_exit, args=(finished.pid,))
    waiter.start()
    waiter.join(timeout=5)

    assert not waiter.is_alive()


def test_the_packaged_app_trusts_certifis_certificates(monkeypatch: pytest.MonkeyPatch) -> None:
    import certifi

    monkeypatch.delenv("SSL_CERT_FILE", raising=False)

    use_bundled_certificates()

    assert Path(certifi.where()).exists()
    assert os.environ["SSL_CERT_FILE"] == certifi.where()


def test_the_packaged_app_can_print_any_character(monkeypatch: pytest.MonkeyPatch) -> None:
    import io

    from app.serve import use_utf8_output

    raw = io.BytesIO()
    monkeypatch.setattr(
        sys, "stdout", io.TextIOWrapper(raw, encoding="cp1252"))

    use_utf8_output()
    print("━━━ Schwab login ━━━")
    sys.stdout.flush()

    assert "━━━ Schwab login".encode() in raw.getvalue()
