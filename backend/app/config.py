import os
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import dotenv_values

# systemd and explicitly exported settings take precedence over the local file.
DATABASE_URL = os.getenv("DATABASE_URL")
if DATABASE_URL is None:
    local_env = Path(__file__).resolve().parents[2] / ".env"
    DATABASE_URL = (
        dotenv_values(local_env, interpolate=False).get("DATABASE_URL")
        or "sqlite:///./company_brain_dev.db"
    )

SUPPORT_TZ = ZoneInfo("Europe/Helsinki")


def today_helsinki() -> date:
    return datetime.now(SUPPORT_TZ).date()
