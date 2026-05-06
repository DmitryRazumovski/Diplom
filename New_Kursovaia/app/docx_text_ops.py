# docx_text_ops.py — замена текста в DOCX с учётом разбиения меток по run'ам
from __future__ import annotations

from typing import Any, Iterable

from docx.text.paragraph import Paragraph


def _paragraph_full_text(paragraph: Paragraph) -> str:
    return "".join(r.text or "" for r in paragraph.runs)


def replace_first_in_paragraph(paragraph: Paragraph, key: str, value: str) -> bool:
    """
    Заменяет первое вхождение key в абзаце, даже если метка разбита на несколько run.
    """
    if not key:
        return False
    runs = list(paragraph.runs)
    if not runs:
        return False
    full = "".join(r.text or "" for r in runs)
    pos = full.find(key)
    if pos < 0:
        return False
    end = pos + len(key)

    acc = 0
    start_i = start_off = end_i = end_off = -1
    for i, r in enumerate(runs):
        t = r.text or ""
        ln = len(t)
        if start_i < 0 and pos < acc + ln:
            start_i, start_off = i, pos - acc
        if end_i < 0 and end <= acc + ln:
            end_i, end_off = i, end - acc
            break
        acc += ln

    if start_i < 0 or end_i < 0:
        return False

    if start_i == end_i:
        t = runs[start_i].text or ""
        runs[start_i].text = t[:start_off] + value + t[end_off:]
        return True

    t_start = runs[start_i].text or ""
    t_end = runs[end_i].text or ""
    runs[start_i].text = t_start[:start_off] + value
    runs[end_i].text = t_end[end_off:]
    for j in range(start_i + 1, end_i):
        runs[j].text = ""
    return True


def replace_all_keys_in_paragraph(paragraph: Paragraph, mapping: dict[str, str]) -> None:
    keys = sorted(mapping.keys(), key=len, reverse=True)
    changed = True
    while changed:
        changed = False
        full = _paragraph_full_text(paragraph)
        for key in keys:
            if key not in full:
                continue
            if replace_first_in_paragraph(paragraph, key, str(mapping[key])):
                changed = True
                break


def replace_each_key_once_in_paragraph(paragraph: Paragraph, mapping: dict[str, str], done: dict[str, bool]) -> bool:
    """Для каждого ещё не обработанного ключа — не более одной замены в этом абзаце за проход."""
    keys = sorted((k for k in mapping if not done.get(k)), key=len, reverse=True)
    changed = False
    for key in keys:
        if key not in _paragraph_full_text(paragraph):
            continue
        if replace_first_in_paragraph(paragraph, key, str(mapping[key])):
            done[key] = True
            changed = True
    return changed


def iter_body_paragraphs(doc: Any) -> Iterable[Paragraph]:
    for p in doc.paragraphs:
        yield p
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    yield p


def iter_header_footer_paragraphs(doc: Any) -> Iterable[Paragraph]:
    for section in doc.sections:
        for part in (getattr(section, "header", None), getattr(section, "footer", None)):
            if part is None:
                continue
            try:
                for p in part.paragraphs:
                    yield p
                for table in part.tables:
                    for row in table.rows:
                        for cell in row.cells:
                            for p in cell.paragraphs:
                                yield p
            except Exception:
                continue


def iter_all_paragraphs(doc: Any) -> Iterable[Paragraph]:
    yield from iter_body_paragraphs(doc)
    yield from iter_header_footer_paragraphs(doc)
