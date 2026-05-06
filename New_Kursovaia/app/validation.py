from __future__ import annotations

import re

_DATE_RE = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
_PHONE_RE = re.compile(r"^[+\d()\-\s]{5,32}$")


def clean_text(value, *, max_len: int | None = None) -> str:
    text = str(value or "").strip()
    if max_len is not None:
        text = text[:max_len]
    return text


def clean_optional(value, *, max_len: int | None = None) -> str | None:
    text = clean_text(value, max_len=max_len)
    return text or None


def validate_date_or_empty(value: str | None, label: str) -> tuple[bool, str]:
    v = clean_text(value)
    if not v:
        return True, ""
    if not _DATE_RE.fullmatch(v):
        return False, f"Поле '{label}' должно быть в формате дд.мм.гггг."
    return True, ""


def validate_phone_or_empty(value: str | None) -> tuple[bool, str]:
    v = clean_text(value)
    if not v:
        return True, ""
    if not _PHONE_RE.fullmatch(v):
        return False, "Телефон содержит недопустимые символы."
    return True, ""


def validate_positive_int_str(value: str | None, label: str, *, required: bool) -> tuple[bool, str]:
    v = clean_text(value)
    if not v:
        return (False, f"Укажите '{label}'.") if required else (True, "")
    if not v.isdigit() or int(v) <= 0:
        return False, f"Поле '{label}' должно быть положительным числом."
    return True, ""
