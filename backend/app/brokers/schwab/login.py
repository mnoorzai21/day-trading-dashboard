"""Log in to Schwab or check the saved login.

Usage (from the backend folder):
    python -m app.brokers.schwab.login           # open the browser and log in
    python -m app.brokers.schwab.login --status  # show when the next login is needed
"""

import argparse
from datetime import timedelta

from app.brokers.schwab.auth import SchwabAuthError, login, read_token_status
from app.config import get_settings


def _print_status() -> int:
    settings = get_settings()
    status = read_token_status(settings.schwab_token_file)
    if status is None:
        print("Not logged in to Schwab yet.")
        return 1
    expires_local = status.expires_at.astimezone()  # this computer's time zone
    if status.is_expired:
        print(
            f"Schwab login expired on {expires_local:%a %b %d, %I:%M %p}. Log in again.")
        return 1
    hours_left = status.time_left.total_seconds() / 3600
    print(f"Schwab login valid for {hours_left:.1f} more hours.")
    print(f"Next login needed by {expires_local:%a %b %d, %I:%M %p}.")
    warning = timedelta(hours=settings.schwab_login_warning_hours)
    if status.expires_soon(warning):
        print("Reminder: log in again soon.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Log in to Schwab or check the saved login.")
    parser.add_argument("--status", action="store_true",
                        help="show login status only")
    args = parser.parse_args()

    if args.status:
        return _print_status()

    try:
        login()
    except SchwabAuthError as exc:
        print(f"Error: {exc}")
        return 1
    except Exception as exc:  # noqa: BLE001 - top-level CLI: show any login failure clearly
        print(f"Schwab login failed: {exc}")
        print("Tip: close old Schwab and 127.0.0.1 tabs, then paste the login link")
        print("into a private browser window and try again.")
        return 1
    print("Logged in to Schwab. Token saved locally.")
    return _print_status()


if __name__ == "__main__":
    raise SystemExit(main())
