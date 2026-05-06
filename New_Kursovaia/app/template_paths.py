# Папка template (рядом со скриптами) и имена файлов по типу документа
from __future__ import annotations

import os
from pathlib import Path


def _project_root() -> Path:
    p = Path(__file__).resolve().parent
    for parent in [p, *p.parents]:
        if (parent / "requirements.txt").is_file():
            return parent
    return Path(__file__).resolve().parent


_PROJECT_ROOT = _project_root()
TEMPLATE_DIR = _PROJECT_ROOT / "template"

DEFAULT_TEMPLATE_NAMES = {
    "apartment": "template_apartment.docx",
    "vehicle": "template_vehicle.docx",
}

_STUB_APARTMENT = " ".join(
    [
        "{BuyerName}",
        "{BuyerBirthDate}",
        "{BuyerPassportSeries}",
        "{BuyerPassportNumber}",
        "{BuyerPassportIssuedDate}",
        "{BuyerPassportIssuedBy}",
        "{BuyerAddress}",
        "{BuyerPhone}",
        "{BuyerPlaceOfBirth}",
        "{SellerName}",
        "{SellerBirthDate}",
        "{SellerPassportSeries}",
        "{SellerPassportNumber}",
        "{SellerPassportIssuedDate}",
        "{SellerPassportIssuedBy}",
        "{SellerAddress}",
        "{SellerPhone}",
        "{SellerPlaceOfBirth}",
        "{PropertyAddress}",
        "{PropertyArea}",
        "{PropertyLivingArea}",
        "{PropertyRooms}",
        "{PropertyFloor}",
        "{PropertyTotalFloors}",
        "{PropertyCadastralNumber}",
        "{PropertyPrice}",
        "{PropertySellerID}",
        "{PropertyBuyerID}",
        "{PropertyRegistryDate}",
        "{PropertyExtractDate}",
        "{PropertyExtractNumber}",
        "{PropertyOwnershipDoc}",
        "{Date}",
    ]
)

_STUB_VEHICLE = " ".join(
    [
        "{BuyerName}",
        "{BuyerPassportSeries}",
        "{BuyerPassportNumber}",
        "{BuyerPassportIssuedDate}",
        "{BuyerPassportIssuedBy}",
        "{BuyerAddress}",
        "{SellerName}",
        "{SellerPassportSeries}",
        "{SellerPassportNumber}",
        "{SellerPassportIssuedDate}",
        "{SellerPassportIssuedBy}",
        "{SellerAddress}",
        "{VehicleBrandModel}",
        "{VehicleCategory}",
        "{VehicleTypePTS}",
        "{VehicleRegNumber}",
        "{VehicleVIN}",
        "{VehicleYear}",
        "{VehicleEngine}",
        "{VehicleChassis}",
        "{VehicleBody}",
        "{VehicleColor}",
        "{VehiclePrice}",
        "{Date}",
    ]
)

_STUB_TEXT = {
    "apartment": _STUB_APARTMENT,
    "vehicle": _STUB_VEHICLE,
}


def template_dir() -> Path:
    TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
    return TEMPLATE_DIR


def list_template_docx_files() -> list[str]:
    """Имена всех .docx в папке template (для вкладки template)."""
    d = template_dir()
    if not d.is_dir():
        return []
    return sorted(p.name for p in d.iterdir() if p.is_file() and p.suffix.lower() == ".docx")


def resolve_contract_template_path(stored: str) -> str | None:
    """
    Восстанавливает путь к .docx для шаблона-кнопки.
    Если в БД сохранён абсолютный/относительный путь к существующему файлу — используется он,
    иначе ищется файл с таким именем в папке template/.
    """
    s = (stored or "").strip()
    if not s:
        return None
    if os.path.isfile(s):
        return str(Path(s).resolve())
    base = os.path.basename(s.replace("\\", "/"))
    if not base:
        return None
    cand = template_dir() / base
    if cand.is_file():
        return str(cand.resolve())
    return None


def ensure_default_templates() -> None:
    """Создаёт папку template и недостающие .docx-заготовки с плейсхолдерами."""
    try:
        from docx import Document
        from docx.shared import Pt
    except ImportError:
        return

    template_dir()
    for doc_type, fname in DEFAULT_TEMPLATE_NAMES.items():
        path = TEMPLATE_DIR / fname
        if path.is_file():
            continue
        body = _STUB_TEXT.get(doc_type)
        if not body:
            continue
        doc = Document()
        doc.add_heading("Шаблон-заготовка (замените своим файлом с тем же именем)", level=1)
        p = doc.add_paragraph()
        run = p.add_run(body)
        run.font.name = "Times New Roman"
        run.font.size = Pt(11)
        doc.save(str(path))


def expected_template_path(doc_type: str) -> Path:
    name = DEFAULT_TEMPLATE_NAMES.get(doc_type, "unknown.docx")
    return template_dir() / name


def default_template_path(doc_type: str) -> Path | None:
    p = expected_template_path(doc_type)
    return p if p.is_file() else None
