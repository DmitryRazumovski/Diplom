from __future__ import annotations

import shutil
import re
from pathlib import Path

from docx import Document

from .template_paths import template_dir

_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _normalize_template_name(name: str) -> str:
    raw = (name or "").strip()
    if not raw:
        raise ValueError("Укажите имя файла шаблона.")
    if not raw.lower().endswith(".docx"):
        raw += ".docx"
    if not _SAFE_NAME_RE.fullmatch(raw):
        raise ValueError(
            "Имя файла может содержать только латиницу, цифры, '.', '_' и '-'."
        )
    return raw


def create_empty_template(name: str) -> Path:
    file_name = _normalize_template_name(name)
    dst = template_dir() / file_name
    if dst.exists():
        raise FileExistsError("Файл с таким именем уже существует.")
    doc = Document()
    doc.add_paragraph("Новый шаблон. Добавьте метки вида {TagName}.")
    doc.save(str(dst))
    return dst


def list_templates() -> list[str]:
    d = template_dir()
    return sorted(
        p.name for p in d.iterdir() if p.is_file() and p.suffix.lower() == ".docx"
    )


def import_template(src_path: str, target_name: str | None = None) -> Path:
    src = Path(src_path)
    if not src.is_file():
        raise FileNotFoundError("Выбранный файл не найден.")
    if src.suffix.lower() != ".docx":
        raise ValueError("Импортируется только формат .docx.")
    final_name = (
        _normalize_template_name(target_name)
        if target_name
        else _normalize_template_name(src.name)
    )
    dst = template_dir() / final_name
    if dst.exists():
        raise FileExistsError("Файл с таким именем уже есть в папке template.")
    shutil.copy2(src, dst)
    return dst


def delete_template(name: str) -> None:
    file_name = _normalize_template_name(name)
    target = template_dir() / file_name
    if not target.is_file():
        raise FileNotFoundError("Файл шаблона не найден.")
    target.unlink()


def rename_template(old_name: str, new_name: str) -> Path:
    old_file = _normalize_template_name(old_name)
    new_file = _normalize_template_name(new_name)
    src = template_dir() / old_file
    dst = template_dir() / new_file
    if not src.is_file():
        raise FileNotFoundError("Исходный файл шаблона не найден.")
    if dst.exists():
        raise FileExistsError("Файл с новым именем уже существует.")
    src.rename(dst)
    return dst
