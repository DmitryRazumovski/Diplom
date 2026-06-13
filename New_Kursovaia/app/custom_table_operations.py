from __future__ import annotations

import json
import re

from sqlalchemy import text

from . import database as _db

_RU_TO_LAT = {
    "а": "a",
    "б": "b",
    "в": "v",
    "г": "g",
    "д": "d",
    "е": "e",
    "ё": "e",
    "ж": "zh",
    "з": "z",
    "и": "i",
    "й": "y",
    "к": "k",
    "л": "l",
    "м": "m",
    "н": "n",
    "о": "o",
    "п": "p",
    "р": "r",
    "с": "s",
    "т": "t",
    "у": "u",
    "ф": "f",
    "х": "kh",
    "ц": "ts",
    "ч": "ch",
    "ш": "sh",
    "щ": "sch",
    "ъ": "",
    "ы": "y",
    "ь": "",
    "э": "e",
    "ю": "yu",
    "я": "ya",
}


def _transliterate_ru(text: str) -> str:
    out: list[str] = []
    for ch in text:
        low = ch.lower()
        if low in _RU_TO_LAT:
            piece = _RU_TO_LAT[low]
            if ch.isupper() and piece:
                piece = piece[0].upper() + piece[1:]
            out.append(piece)
        else:
            out.append(ch)
    return "".join(out)


def _ensure_meta_table() -> None:
    with _db.engine.begin() as conn:
        conn.execute(text("""
                CREATE TABLE IF NOT EXISTS custom_tables (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL UNIQUE,
                    table_name TEXT NOT NULL UNIQUE,
                    fields_json TEXT NOT NULL
                )
                """))


def _slug(raw: str) -> str:
    translit = _transliterate_ru((raw or "").strip())
    s = re.sub(r"[^0-9a-zA-Z_]+", "_", translit).strip("_").lower()
    return s[:50]


def create_custom_table(title: str, field_names: list[str]) -> tuple[bool, str]:
    _ensure_meta_table()
    t = (title or "").strip()
    if not t:
        return False, "Введите название таблицы."
    cleaned: list[str] = []
    seen: set[str] = set()
    for f in field_names:
        name = (f or "").strip()
        if not name:
            continue
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(name)
    if not cleaned:
        return False, "Добавьте хотя бы одно поле."

    table_slug = _slug(t)
    if not table_slug:
        return False, "Название таблицы должно содержать латиницу/цифры."
    table_name = f"custom_{table_slug}"

    fields = []
    used_cols: set[str] = set()
    for idx, name in enumerate(cleaned, start=1):
        col = _slug(name) or f"field_{idx}"
        if col in used_cols:
            col = f"{col}_{idx}"
        used_cols.add(col)
        fields.append(
            {"name": name, "column": col, "placeholder": f"{{Ext_{table_slug}_{col}}}"}
        )

    col_sql = ", ".join(f'"{f["column"]}" TEXT' for f in fields)
    ddl = (
        f'CREATE TABLE "{table_name}" (id INTEGER PRIMARY KEY AUTOINCREMENT, {col_sql})'
    )

    try:
        with _db.engine.begin() as conn:
            exists = conn.execute(
                text(
                    "SELECT COUNT(*) FROM custom_tables WHERE title=:t OR table_name=:tn"
                ),
                {"t": t, "tn": table_name},
            ).scalar()
            if exists and int(exists) > 0:
                return False, "Таблица с таким названием уже существует."
            conn.execute(text(ddl))
            conn.execute(
                text(
                    "INSERT INTO custom_tables (title, table_name, fields_json) VALUES (:t, :tn, :fj)"
                ),
                {
                    "t": t,
                    "tn": table_name,
                    "fj": json.dumps(fields, ensure_ascii=False),
                },
            )
            applies_scope = f"custom:{table_name}"
            for f in fields:
                conn.execute(
                    text(
                        "INSERT INTO template_fields (display_name, placeholder, applies_to) "
                        "VALUES (:name, :ph, :scope)"
                    ),
                    {
                        "name": str(f["name"]),
                        "ph": str(f["placeholder"]),
                        "scope": applies_scope,
                    },
                )
        return True, "Таблица создана."
    except Exception as e:
        return False, str(e)


def list_custom_tables() -> list[tuple[int, str, str, list[dict]]]:
    _ensure_meta_table()
    with _db.engine.begin() as conn:
        rows = conn.execute(
            text(
                "SELECT id, title, table_name, fields_json FROM custom_tables ORDER BY title"
            )
        ).all()
    out = []
    for rid, title, table_name, fields_json in rows:
        try:
            fields = json.loads(fields_json) if fields_json else []
        except Exception:
            fields = []
        out.append(
            (
                int(rid),
                str(title),
                str(table_name),
                fields if isinstance(fields, list) else [],
            )
        )
    return out


def delete_custom_table(table_id: int) -> tuple[bool, str]:
    _ensure_meta_table()
    try:
        with _db.engine.begin() as conn:
            row = conn.execute(
                text("SELECT table_name, fields_json FROM custom_tables WHERE id=:id"),
                {"id": int(table_id)},
            ).first()
            if not row:
                return False, "Таблица не найдена."
            table_name = str(row[0])
            raw_fields = row[1]
            applies_scope = f"custom:{table_name}"
            placeholders: list[str] = []
            try:
                parsed_fields = json.loads(raw_fields) if raw_fields else []
                if isinstance(parsed_fields, list):
                    placeholders = [
                        str(f.get("placeholder"))
                        for f in parsed_fields
                        if isinstance(f, dict) and f.get("placeholder")
                    ]
            except Exception:
                placeholders = []
            conn.execute(
                text(
                    "DELETE FROM template_field_values "
                    "WHERE field_id IN (SELECT id FROM template_fields WHERE applies_to=:scope)"
                ),
                {"scope": applies_scope},
            )
            conn.execute(
                text("DELETE FROM template_fields WHERE applies_to=:scope"),
                {"scope": applies_scope},
            )

            conn.execute(
                text(
                    "DELETE FROM template_tag_values "
                    "WHERE tag_id IN (SELECT id FROM template_tags WHERE applies_to=:scope)"
                ),
                {"scope": applies_scope},
            )
            conn.execute(
                text("DELETE FROM template_tags WHERE applies_to=:scope"),
                {"scope": applies_scope},
            )
            if placeholders:
                ph_params = {f"ph{i}": ph for i, ph in enumerate(placeholders)}
                in_sql = ", ".join(f":ph{i}" for i in range(len(placeholders)))
                conn.execute(
                    text(
                        "DELETE FROM template_tag_values "
                        f"WHERE tag_id IN (SELECT id FROM template_tags WHERE placeholder IN ({in_sql}))"
                    ),
                    ph_params,
                )
                conn.execute(
                    text(f"DELETE FROM template_tags WHERE placeholder IN ({in_sql})"),
                    ph_params,
                )
            conn.execute(text(f'DROP TABLE IF EXISTS "{table_name}"'))
            conn.execute(
                text("DELETE FROM custom_tables WHERE id=:id"), {"id": int(table_id)}
            )
        return True, "Таблица удалена."
    except Exception as e:
        return False, str(e)


def list_rows(table_name: str, fields: list[dict]) -> list[tuple]:
    cols = [f.get("column") for f in fields if f.get("column")]
    select_cols = ", ".join(["id", *[f'"{c}"' for c in cols]])
    with _db.engine.begin() as conn:
        rows = conn.execute(
            text(f'SELECT {select_cols} FROM "{table_name}" ORDER BY id')
        ).all()
    return [tuple(r) for r in rows]


def insert_row(table_name: str, values: dict[str, str]) -> tuple[bool, str]:
    cols = [c for c in values.keys()]
    if not cols:
        return False, "Нет данных для вставки."
    col_sql = ", ".join(f'"{c}"' for c in cols)
    val_sql = ", ".join(f":{c}" for c in cols)
    try:
        with _db.engine.begin() as conn:
            conn.execute(
                text(f'INSERT INTO "{table_name}" ({col_sql}) VALUES ({val_sql})'),
                values,
            )
        return True, "Строка добавлена."
    except Exception as e:
        return False, str(e)


def update_row(
    table_name: str, row_id: int, values: dict[str, str]
) -> tuple[bool, str]:
    cols = [c for c in values.keys()]
    if not cols:
        return False, "Нет данных для обновления."
    set_sql = ", ".join(f'"{c}"=:{c}' for c in cols)
    payload = dict(values)
    payload["id"] = int(row_id)
    try:
        with _db.engine.begin() as conn:
            conn.execute(
                text(f'UPDATE "{table_name}" SET {set_sql} WHERE id=:id'), payload
            )
        return True, "Строка обновлена."
    except Exception as e:
        return False, str(e)


def delete_row(table_name: str, row_id: int) -> tuple[bool, str]:
    try:
        with _db.engine.begin() as conn:
            conn.execute(
                text(f'DELETE FROM "{table_name}" WHERE id=:id'), {"id": int(row_id)}
            )
        return True, "Строка удалена."
    except Exception as e:
        return False, str(e)


def add_field_to_custom_table(
    scope: str, display_name: str
) -> tuple[bool, str, str | None]:
    _ensure_meta_table()
    scope_txt = (scope or "").strip()
    if not scope_txt.startswith("custom:"):
        return False, "Некорректная область пользовательской таблицы.", None
    name = (display_name or "").strip()
    if not name:
        return False, "Введите название поля.", None

    table_name = scope_txt.split(":", 1)[1]
    try:
        with _db.engine.begin() as conn:
            row = conn.execute(
                text(
                    "SELECT id, title, fields_json FROM custom_tables WHERE table_name=:tn"
                ),
                {"tn": table_name},
            ).first()
            if not row:
                return False, "Пользовательская таблица не найдена.", None
            tid, _title, fields_json = row
            fields = json.loads(fields_json) if fields_json else []
            if not isinstance(fields, list):
                fields = []

            if any(
                isinstance(f, dict)
                and str(f.get("name", "")).strip().lower() == name.lower()
                for f in fields
            ):
                return (
                    False,
                    "Поле с таким названием уже существует в этой таблице.",
                    None,
                )

            base_col = _slug(name) or "field"
            used_cols = {
                str(f.get("column"))
                for f in fields
                if isinstance(f, dict) and f.get("column")
            }
            col = base_col
            idx = 2
            while col in used_cols:
                col = f"{base_col}_{idx}"
                idx += 1
            table_slug = table_name.removeprefix("custom_")
            placeholder = f"{{Ext_{table_slug}_{col}}}"

            conn.execute(text(f'ALTER TABLE "{table_name}" ADD COLUMN "{col}" TEXT'))
            fields.append({"name": name, "column": col, "placeholder": placeholder})
            conn.execute(
                text("UPDATE custom_tables SET fields_json=:fj WHERE id=:id"),
                {"fj": json.dumps(fields, ensure_ascii=False), "id": int(tid)},
            )
            conn.execute(
                text(
                    "INSERT INTO template_fields (display_name, placeholder, applies_to) "
                    "VALUES (:name, :ph, :scope)"
                ),
                {"name": name, "ph": placeholder, "scope": scope_txt},
            )
        return True, f"Поле добавлено. Метка для шаблона: {placeholder}", placeholder
    except Exception as e:
        return False, str(e), None
