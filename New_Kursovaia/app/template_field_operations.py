from __future__ import annotations

import hashlib
import re

from sqlalchemy import func, select

from .database import session_scope
from .models import (
    APPLIES_REAL_ESTATE,
    APPLIES_USER,
    APPLIES_VEHICLE,
    TemplateField,
    TemplateFieldValue,
)
from .builtin_tags import is_reserved_entity_field
from .custom_table_operations import add_field_to_custom_table

APPLIES_LABELS = {
    APPLIES_USER: "Пользователь",
    APPLIES_REAL_ESTATE: "Недвижимость",
    APPLIES_VEHICLE: "Автомобиль",
}

APPLIES_PLACEHOLDER_PREFIX = {
    APPLIES_USER: "User",
    APPLIES_REAL_ESTATE: "RealEstate",
    APPLIES_VEHICLE: "Vehicle",
}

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


def _slug_part(display_name: str) -> str:
    t = (display_name or "").strip()
    translit = _transliterate_ru(t)
    ascii_part = re.sub(r"[^0-9a-zA-Z]+", "_", translit).strip("_")
    if len(ascii_part) >= 2:
        return ascii_part[:50]
    return hashlib.sha256(t.encode("utf-8")).hexdigest()[:14]


def _allocate_placeholder(session, display_name: str, applies_to: str) -> str:
    base = _slug_part(display_name) or "Field"
    scope_prefix = APPLIES_PLACEHOLDER_PREFIX.get(applies_to)
    if not scope_prefix:
        raise ValueError("Некорректная область применения.")
    for n in range(0, 500):
        inner = (base if n == 0 else f"{base}_{n}")[:44]
        ph = "{" + f"Ext_{scope_prefix}_{inner}" + "}"
        cnt = session.scalar(
            select(func.count())
            .select_from(TemplateField)
            .where(TemplateField.placeholder == ph)
        )
        if not cnt:
            return ph
    raise RuntimeError("Не удалось сформировать уникальную метку.")


def list_template_fields() -> list[tuple[int, str, str, str]]:
    with session_scope() as s:
        rows = s.scalars(select(TemplateField).order_by(TemplateField.id)).all()
    return [(r.id, r.display_name, r.placeholder, r.applies_to) for r in rows]


def add_template_field(display_name: str, applies_to: str) -> tuple[bool, str]:
    name = (display_name or "").strip()
    if not name:
        return False, "Введите название поля."
    if applies_to.startswith("custom:"):
        ok, msg, _placeholder = add_field_to_custom_table(applies_to, name)
        return ok, msg
    if applies_to not in (APPLIES_USER, APPLIES_REAL_ESTATE, APPLIES_VEHICLE):
        return False, "Некорректная область применения."
    try:
        with session_scope() as s:
            ph = _allocate_placeholder(s, name, applies_to)
            if is_reserved_entity_field(applies_to, ph):
                return (
                    False,
                    "Такое поле уже входит в стандартную карточку записи "
                    "(ФИО, адрес, паспорт и т.п.) и отдельно не добавляется.",
                )
            s.add(
                TemplateField(display_name=name, placeholder=ph, applies_to=applies_to)
            )
        return True, f"Поле добавлено. Метка для шаблона: {ph}"
    except Exception as e:
        return False, str(e)


def delete_template_field(field_id: int) -> tuple[bool, str]:
    try:
        with session_scope() as s:
            obj = s.get(TemplateField, int(field_id))
            if not obj:
                return False, "Поле не найдено."
            s.delete(obj)
        return True, "Поле и связанные значения удалены."
    except Exception as e:
        return False, str(e)


def prune_redundant_template_fields() -> int:
    removed = 0
    with session_scope() as s:
        rows = s.scalars(select(TemplateField)).all()
        for field in rows:
            if is_reserved_entity_field(field.applies_to, field.placeholder):
                s.delete(field)
                removed += 1
    return removed


def get_editor_rows(applies_to: str, entity_id: int) -> list[tuple[int, str, str, str]]:
    with session_scope() as s:
        fields = s.scalars(
            select(TemplateField)
            .where(TemplateField.applies_to == applies_to)
            .order_by(TemplateField.id)
        ).all()
        out: list[tuple[int, str, str, str]] = []
        for f in fields:
            if is_reserved_entity_field(applies_to, f.placeholder):
                continue
            val = s.scalar(
                select(TemplateFieldValue).where(
                    TemplateFieldValue.field_id == f.id,
                    TemplateFieldValue.entity_id == int(entity_id),
                )
            )
            out.append(
                (
                    f.id,
                    f.display_name,
                    f.placeholder,
                    val.value if val and val.value else "",
                )
            )
    return out


def save_entity_field_values(
    entity_id: int, field_values: list[tuple[int, str]]
) -> tuple[bool, str]:
    try:
        with session_scope() as s:
            for field_id, raw in field_values:
                text = raw if raw is not None else ""
                existing = s.scalar(
                    select(TemplateFieldValue).where(
                        TemplateFieldValue.field_id == int(field_id),
                        TemplateFieldValue.entity_id == int(entity_id),
                    )
                )
                if existing:
                    existing.value = text or None
                else:
                    s.add(
                        TemplateFieldValue(
                            field_id=int(field_id),
                            entity_id=int(entity_id),
                            value=text or None,
                        )
                    )
        return True, "Сохранено."
    except Exception as e:
        return False, str(e)


def custom_replacements_for(entity_pairs: list[tuple[str, int]]) -> dict[str, str]:
    out: dict[str, str] = {}
    with session_scope() as s:
        for applies_to, eid in entity_pairs:
            rows = s.execute(
                select(TemplateField.placeholder, TemplateFieldValue.value)
                .join(
                    TemplateFieldValue, TemplateField.id == TemplateFieldValue.field_id
                )
                .where(
                    TemplateField.applies_to == applies_to,
                    TemplateFieldValue.entity_id == int(eid),
                )
            ).all()
            for ph, val in rows:
                out[str(ph)] = val if val is not None else ""
    return out
