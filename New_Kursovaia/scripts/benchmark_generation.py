"""
Проверка скорости подстановки меток в DOCX (локальный микробенчмарк).

Запуск из корня проекта:
  python scripts/benchmark_generation.py

Требует установленного пакета python-docx. БД не используется.
"""
from __future__ import annotations

import os
import statistics
import tempfile
import time
from pathlib import Path

import sys

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from docx import Document

from app.document_generator import _replace_in_document


def _make_doc_with_split_tag() -> Document:
    doc = Document()
    p = doc.add_paragraph()
    p.add_run("{Buy")
    p.add_run("erName}")
    p.add_run(" suffix")
    return doc


def main() -> None:
    n = 80
    times: list[float] = []
    for _ in range(n):
        doc = _make_doc_with_split_tag()
        t0 = time.perf_counter()
        _replace_in_document(doc, {"{BuyerName}": "Иванов Иван Иванович"})
        times.append(time.perf_counter() - t0)
        fd, path = tempfile.mkstemp(suffix=".docx")
        try:
            os.close(fd)
            doc.save(path)
        finally:
            try:
                os.remove(path)
            except OSError:
                pass

    print(f"Прогонов: {n}")
    print(f"Среднее: {statistics.mean(times)*1000:.2f} мс")
    print(f"Медиана: {statistics.median(times)*1000:.2f} мс")
    print(f"Макс:    {max(times)*1000:.2f} мс")


if __name__ == "__main__":
    main()
