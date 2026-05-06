from __future__ import annotations

import re
from collections import Counter

from docx import Document

TAG_RE = re.compile(r"\{[^}\r\n]+\}")


def inspect_template(path: str) -> dict:
    doc = Document(path)
    paragraphs = list(doc.paragraphs)
    table_cells = []
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                table_cells.extend(cell.paragraphs)

    counter: Counter[str] = Counter()
    for p in paragraphs:
        counter.update(TAG_RE.findall(p.text or ""))
    for p in table_cells:
        counter.update(TAG_RE.findall(p.text or ""))

    return {
        "paragraph_count": len(paragraphs),
        "table_count": len(doc.tables),
        "table_paragraph_count": len(table_cells),
        "tags": sorted(counter.items(), key=lambda x: (x[0])),
    }
