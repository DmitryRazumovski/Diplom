# settings_store.py — локальные настройки приложения (JSON)
from __future__ import annotations

import json
from pathlib import Path


def _project_root() -> Path:
    p = Path(__file__).resolve().parent
    for parent in [p, *p.parents]:
        if (parent / "requirements.txt").is_file():
            return parent
    return Path(__file__).resolve().parent


_DATA_DIR = _project_root() / "data"
_SETTINGS_PATH = _DATA_DIR / "app_settings.json"


def settings_path() -> Path:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    return _SETTINGS_PATH


def load_settings() -> dict:
    path = settings_path()
    if not path.is_file():
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_settings(data: dict) -> None:
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_database_url() -> str | None:
    raw = load_settings().get("database_url")
    if raw is None:
        return None
    s = str(raw).strip()
    return s if s else None


def set_database_url(url: str | None) -> None:
    data = load_settings()
    if url is None or not str(url).strip():
        data.pop("database_url", None)
    else:
        data["database_url"] = str(url).strip()
    save_settings(data)
