from app.modules.settings.schemas import AppSettings
from app.shared.db import connect


def load_settings() -> AppSettings:
    with connect() as conn:
        row = conn.execute("SELECT body FROM settings WHERE id = 1").fetchone()
    return AppSettings.model_validate_json(row["body"]) if row else AppSettings()


def save_settings(settings: AppSettings) -> None:
    with connect() as conn:
        body = settings.model_dump_json()
        conn.execute("INSERT OR REPLACE INTO settings (id, body) VALUES (1, ?)", (body,))
