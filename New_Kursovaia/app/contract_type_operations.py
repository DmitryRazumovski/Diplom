from __future__ import annotations

import json

from sqlalchemy import select

from .database import session_scope
from .models import APPLIES_REAL_ESTATE, APPLIES_USER, APPLIES_VEHICLE, ContractType


def list_contract_types() -> list[tuple[int, str, str, str, str | None, list[str]]]:
    with session_scope() as s:
        rows = s.scalars(select(ContractType).order_by(ContractType.title)).all()
    out = []
    for r in rows:
        tags = []
        if r.unknown_tags_json:
            try:
                parsed = json.loads(r.unknown_tags_json)
                if isinstance(parsed, list):
                    tags = [str(x) for x in parsed]
            except Exception:
                tags = []
        out.append(
            (
                r.id,
                r.title,
                r.template_filename,
                r.applies_to,
                r.custom_table_name,
                tags,
            )
        )
    return out


def add_contract_type(
    title: str,
    template_filename: str,
    applies_to: str,
    custom_table_name: str | None = None,
    unknown_tags: list[str] | None = None,
) -> tuple[bool, str]:
    t = (title or "").strip()
    fn = (template_filename or "").strip()
    if not t:
        return False, "Укажите название договора."
    if not fn:
        return False, "Не задан файл шаблона."
    if applies_to not in (APPLIES_USER, APPLIES_REAL_ESTATE, APPLIES_VEHICLE):
        return False, "Некорректная область применения."
    try:
        tags_json = (
            json.dumps([str(x) for x in (unknown_tags or [])], ensure_ascii=False)
            if unknown_tags
            else None
        )
        with session_scope() as s:
            s.add(
                ContractType(
                    title=t,
                    template_filename=fn,
                    applies_to=applies_to,
                    custom_table_name=(custom_table_name or "").strip() or None,
                    unknown_tags_json=tags_json,
                )
            )
        return True, "Тип договора добавлен."
    except Exception as e:
        return False, str(e)


def delete_contract_type(contract_id: int) -> tuple[bool, str]:
    try:
        with session_scope() as s:
            obj = s.get(ContractType, int(contract_id))
            if not obj:
                return False, "Тип договора не найден."
            s.delete(obj)
        return True, "Тип договора удалён."
    except Exception as e:
        return False, str(e)
