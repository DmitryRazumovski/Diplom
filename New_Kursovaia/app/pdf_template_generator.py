from __future__ import annotations

import os
import sys

from .custom_table_operations import list_custom_tables, list_rows
from .data_fetching import get_apartment_data, get_user_data, get_vehicle_data
from .helpers import get_current_date
from .models import APPLIES_REAL_ESTATE, APPLIES_USER, APPLIES_VEHICLE
from .template_field_operations import custom_replacements_for


def pymupdf_available() -> bool:
    try:
        import fitz  # noqa: F401

        return True
    except ImportError:
        return False


def _merge_custom_fields(replacements: dict, *entity_pairs: tuple[str, int]) -> None:
    replacements.update(custom_replacements_for(list(entity_pairs)))


def _add_aliases(replacements: dict, aliases: dict[str, str]) -> None:
    for old_tag, new_tag in aliases.items():
        if old_tag in replacements:
            replacements[new_tag] = replacements[old_tag]


def _unicode_ttf_for_pdf() -> str | None:
    windir = os.environ.get("WINDIR", "")
    candidates = [
        os.path.join(windir, "Fonts", "arial.ttf") if windir else "",
        os.path.join(windir, "Fonts", "calibri.ttf") if windir else "",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            return p
    return None


def _placeholder_text_rect(fitz_mod, r, text: str, fontsize: float):
    char_w = fontsize * 0.58
    min_w = max(float(r.width), min(520.0, max(48.0, len(text) * char_w + 8.0)))
    min_h = max(float(r.height), fontsize * 1.4)
    return fitz_mod.Rect(r.x0, r.y0, r.x0 + min_w, r.y0 + min_h)


def _write_filled_pdf_with_text_redaction(
    template_path: str, output_path: str, replacements: dict[str, str], fitz
) -> None:
    """
    Ищет в PDF литеральные строки меток (например {BuyerName}) и подменяет их значениями.
    Сначала redaction без текста, затем insert_textbox с fontfile (Arial/DejaVu) — иначе
    встроенный Helvetica не рисует кириллицу (в просмотрщике «????»).
    """
    font_path = _unicode_ttf_for_pdf()
    if not font_path:
        raise ValueError(
            "Не найден системный TTF-шрифт с кириллицей (Arial/Calibri в Windows или "
            "DejaVu/Liberation в Linux). Без него подстановка русского текста в PDF невозможна."
        )

    doc = fitz.open(template_path)
    keys = sorted((k for k in replacements if k is not None and str(k)), key=lambda k: len(str(k)), reverse=True)
    font_slot = 0

    def _next_font_name() -> str:
        nonlocal font_slot
        font_slot += 1
        return f"phf{font_slot}"

    try:
        for page in doc:
            for key in keys:
                key_s = str(key)
                val = replacements[key]
                text_val = "" if val is None else str(val)
                while True:
                    rects = page.search_for(key_s, quads=False)
                    if not rects:
                        break
                    stored = [fitz.Rect(x) for x in rects]
                    for r in stored:
                        page.add_redact_annot(r, cross_out=False)
                    page.apply_redactions()
                    for r in stored:
                        fsize = 11.0
                        tb = _placeholder_text_rect(fitz, r, text_val, fsize)
                        fname = _next_font_name()
                        rc = page.insert_textbox(
                            tb,
                            text_val,
                            fontfile=font_path,
                            fontname=fname,
                            fontsize=fsize,
                            color=(0, 0, 0),
                            align=0,
                        )
                        while rc < 0 and fsize >= 6.0:
                            fsize -= 0.5
                            tb = _placeholder_text_rect(fitz, r, text_val, fsize)
                            fname = _next_font_name()
                            rc = page.insert_textbox(
                                tb,
                                text_val,
                                fontfile=font_path,
                                fontname=fname,
                                fontsize=fsize,
                                color=(0, 0, 0),
                                align=0,
                            )
        doc.save(output_path, garbage=4, deflate=True)
    finally:
        doc.close()


def _write_filled_pdf(template_path: str, output_path: str, replacements: dict[str, str]) -> None:
    try:
        import fitz  # PyMuPDF
    except ImportError:
        exe = sys.executable
        raise ValueError(
            "Для сохранения PDF с подстановкой меток нужен пакет PyMuPDF (импорт «fitz»).\n\n"
            f"Текущий интерпретатор Python:\n{exe}\n\n"
            f"Установите:\n  \"{exe}\" -m pip install pymupdf\n\n"
            "В PyCharm: Settings → Python Interpreter — выберите .venv проекта."
        ) from None
    _write_filled_pdf_with_text_redaction(template_path, output_path, replacements, fitz)


def _build_re_apartment_replacements(buyer_id: int, seller_id: int, apartment_id: int) -> dict[str, str]:
    buyer = get_user_data(buyer_id)
    seller = get_user_data(seller_id)
    apt = get_apartment_data(apartment_id)

    if not buyer:
        raise ValueError(f"Покупатель с ID={buyer_id} не найден в базе.")
    if not seller:
        raise ValueError(f"Продавец с ID={seller_id} не найден в базе.")
    if not apt:
        raise ValueError(f"Объект недвижимости с ID={apartment_id} не найден.")

    replacements = {
        "{BuyerName}": buyer[0],
        "{BuyerBirthDate}": buyer[1],
        "{BuyerPassportSeries}": buyer[2],
        "{BuyerPassportNumber}": buyer[3],
        "{BuyerPassportIssuedDate}": buyer[4],
        "{BuyerPassportIssuedBy}": buyer[5],
        "{BuyerAddress}": buyer[6],
        "{BuyerPhone}": buyer[7],
        "{BuyerPlaceOfBirth}": buyer[8],
        "{SellerName}": seller[0],
        "{SellerBirthDate}": seller[1],
        "{SellerPassportSeries}": seller[2],
        "{SellerPassportNumber}": seller[3],
        "{SellerPassportIssuedDate}": seller[4],
        "{SellerPassportIssuedBy}": seller[5],
        "{SellerAddress}": seller[6],
        "{SellerPhone}": seller[7],
        "{SellerPlaceOfBirth}": seller[8],
        "{PropertyAddress}": apt[0],
        "{PropertyArea}": apt[1],
        "{PropertyLivingArea}": apt[2],
        "{PropertyRooms}": apt[3],
        "{PropertyFloor}": apt[4],
        "{PropertyTotalFloors}": apt[5],
        "{PropertyCadastralNumber}": apt[6],
        "{PropertyPrice}": apt[7],
        "{PropertySellerID}": apt[8],
        "{PropertyBuyerID}": apt[9],
        "{PropertyRegistryDate}": apt[10],
        "{PropertyExtractDate}": apt[11],
        "{PropertyExtractNumber}": apt[12],
        "{PropertyOwnershipDoc}": apt[13],
        "{Date}": get_current_date(),
    }
    _merge_custom_fields(
        replacements,
        (APPLIES_USER, buyer_id),
        (APPLIES_USER, seller_id),
        (APPLIES_REAL_ESTATE, apartment_id),
    )
    _add_aliases(
        replacements,
        {
            "{BuyerName}": "{Ext_User_FullName}",
            "{BuyerBirthDate}": "{Ext_User_BirthDate}",
            "{BuyerPassportSeries}": "{Ext_User_PassportSeries}",
            "{BuyerPassportNumber}": "{Ext_User_PassportNumber}",
            "{BuyerPassportIssuedDate}": "{Ext_User_PassportIssuedDate}",
            "{BuyerPassportIssuedBy}": "{Ext_User_PassportIssuedBy}",
            "{BuyerAddress}": "{Ext_User_Address}",
            "{BuyerPhone}": "{Ext_User_Phone}",
            "{BuyerPlaceOfBirth}": "{Ext_User_PlaceOfBirth}",
            "{SellerName}": "{Ext_User_FullName}",
            "{SellerBirthDate}": "{Ext_User_BirthDate}",
            "{SellerPassportSeries}": "{Ext_User_PassportSeries}",
            "{SellerPassportNumber}": "{Ext_User_PassportNumber}",
            "{SellerPassportIssuedDate}": "{Ext_User_PassportIssuedDate}",
            "{SellerPassportIssuedBy}": "{Ext_User_PassportIssuedBy}",
            "{SellerAddress}": "{Ext_User_Address}",
            "{SellerPhone}": "{Ext_User_Phone}",
            "{SellerPlaceOfBirth}": "{Ext_User_PlaceOfBirth}",
            "{PropertyAddress}": "{Ext_RealEstate_Address}",
            "{PropertyArea}": "{Ext_RealEstate_Area}",
            "{PropertyLivingArea}": "{Ext_RealEstate_LivingArea}",
            "{PropertyRooms}": "{Ext_RealEstate_Rooms}",
            "{PropertyFloor}": "{Ext_RealEstate_Floor}",
            "{PropertyTotalFloors}": "{Ext_RealEstate_TotalFloors}",
            "{PropertyCadastralNumber}": "{Ext_RealEstate_CadastralNumber}",
            "{PropertyPrice}": "{Ext_RealEstate_Price}",
            "{PropertySellerID}": "{Ext_RealEstate_SellerID}",
            "{PropertyBuyerID}": "{Ext_RealEstate_BuyerID}",
            "{PropertyRegistryDate}": "{Ext_RealEstate_RegistryDate}",
            "{PropertyExtractDate}": "{Ext_RealEstate_ExtractDate}",
            "{PropertyExtractNumber}": "{Ext_RealEstate_ExtractNumber}",
            "{PropertyOwnershipDoc}": "{Ext_RealEstate_OwnershipDoc}",
            "{Date}": "{Ext_Common_Date}",
        },
    )
    return replacements


def _build_vehicle_replacements(buyer_id: int, seller_id: int, vehicle_id: int) -> dict[str, str]:
    buyer = get_user_data(buyer_id)
    seller = get_user_data(seller_id)
    vehicle = get_vehicle_data(vehicle_id)

    if not buyer:
        raise ValueError(f"Покупатель с ID={buyer_id} не найден в базе.")
    if not seller:
        raise ValueError(f"Продавец с ID={seller_id} не найден в базе.")
    if not vehicle:
        raise ValueError(f"Автомобиль с ID={vehicle_id} не найден.")

    replacements = {
        "{BuyerName}": buyer[0],
        "{BuyerPassportSeries}": buyer[2],
        "{BuyerPassportNumber}": buyer[3],
        "{BuyerPassportIssuedDate}": buyer[4],
        "{BuyerPassportIssuedBy}": buyer[5],
        "{BuyerAddress}": buyer[6],
        "{SellerName}": seller[0],
        "{SellerPassportSeries}": seller[2],
        "{SellerPassportNumber}": seller[3],
        "{SellerPassportIssuedDate}": seller[4],
        "{SellerPassportIssuedBy}": seller[5],
        "{SellerAddress}": seller[6],
        "{VehicleBrandModel}": vehicle[0],
        "{VehicleCategory}": vehicle[1],
        "{VehicleTypePTS}": vehicle[2],
        "{VehicleRegNumber}": vehicle[3],
        "{VehicleVIN}": vehicle[4],
        "{VehicleYear}": vehicle[5],
        "{VehicleEngine}": vehicle[6],
        "{VehicleChassis}": vehicle[7],
        "{VehicleBody}": vehicle[8],
        "{VehicleColor}": vehicle[9],
        "{VehiclePrice}": vehicle[10],
        "{Date}": get_current_date(),
    }
    _merge_custom_fields(
        replacements,
        (APPLIES_USER, buyer_id),
        (APPLIES_USER, seller_id),
        (APPLIES_VEHICLE, vehicle_id),
    )
    _add_aliases(
        replacements,
        {
            "{BuyerName}": "{Ext_User_FullName}",
            "{BuyerPassportSeries}": "{Ext_User_PassportSeries}",
            "{BuyerPassportNumber}": "{Ext_User_PassportNumber}",
            "{BuyerPassportIssuedDate}": "{Ext_User_PassportIssuedDate}",
            "{BuyerPassportIssuedBy}": "{Ext_User_PassportIssuedBy}",
            "{BuyerAddress}": "{Ext_User_Address}",
            "{SellerName}": "{Ext_User_FullName}",
            "{SellerPassportSeries}": "{Ext_User_PassportSeries}",
            "{SellerPassportNumber}": "{Ext_User_PassportNumber}",
            "{SellerPassportIssuedDate}": "{Ext_User_PassportIssuedDate}",
            "{SellerPassportIssuedBy}": "{Ext_User_PassportIssuedBy}",
            "{SellerAddress}": "{Ext_User_Address}",
            "{VehicleBrandModel}": "{Ext_Vehicle_BrandModel}",
            "{VehicleCategory}": "{Ext_Vehicle_Category}",
            "{VehicleTypePTS}": "{Ext_Vehicle_TypePTS}",
            "{VehicleRegNumber}": "{Ext_Vehicle_RegNumber}",
            "{VehicleVIN}": "{Ext_Vehicle_VIN}",
            "{VehicleYear}": "{Ext_Vehicle_Year}",
            "{VehicleEngine}": "{Ext_Vehicle_Engine}",
            "{VehicleChassis}": "{Ext_Vehicle_Chassis}",
            "{VehicleBody}": "{Ext_Vehicle_Body}",
            "{VehicleColor}": "{Ext_Vehicle_Color}",
            "{VehiclePrice}": "{Ext_Vehicle_Price}",
            "{Date}": "{Ext_Common_Date}",
        },
    )
    return replacements


def fill_re_apartment_pdf_template(
    buyer_id: int,
    seller_id: int,
    apartment_id: int,
    template_path: str,
    output_path: str,
) -> None:
    replacements = _build_re_apartment_replacements(buyer_id, seller_id, apartment_id)
    _write_filled_pdf(template_path, output_path, replacements)


def fill_vehicle_pdf_template(
    buyer_id: int,
    seller_id: int,
    vehicle_id: int,
    template_path: str,
    output_path: str,
) -> None:
    replacements = _build_vehicle_replacements(buyer_id, seller_id, vehicle_id)
    _write_filled_pdf(template_path, output_path, replacements)


def fill_template_for_sources_pdf(
    source_pairs: list[tuple[str, int]],
    template_path: str,
    output_path: str,
) -> None:
    if not source_pairs:
        raise ValueError("Выберите хотя бы одну таблицу и укажите ID записи.")
    replacements: dict[str, str] = {"{Date}": get_current_date(), "{Ext_Common_Date}": get_current_date()}
    custom_tables = {table_name: fields for _tid, _title, table_name, fields in list_custom_tables()}

    for applies_to, entity_id in source_pairs:
        eid = int(entity_id)
        if applies_to == APPLIES_USER:
            if not get_user_data(eid):
                raise ValueError(f"Пользователь с ID={eid} не найден.")
            _merge_custom_fields(replacements, (APPLIES_USER, eid))
            continue
        if applies_to == APPLIES_REAL_ESTATE:
            if not get_apartment_data(eid):
                raise ValueError(f"Недвижимость с ID={eid} не найдена.")
            _merge_custom_fields(replacements, (APPLIES_REAL_ESTATE, eid))
            continue
        if applies_to == APPLIES_VEHICLE:
            if not get_vehicle_data(eid):
                raise ValueError(f"Автомобиль с ID={eid} не найден.")
            _merge_custom_fields(replacements, (APPLIES_VEHICLE, eid))
            continue
        if applies_to.startswith("custom:"):
            table_name = applies_to.split(":", 1)[1]
            fields = custom_tables.get(table_name)
            if fields is None:
                raise ValueError(f"Пользовательская таблица '{table_name}' не найдена.")
            rows = list_rows(table_name, fields)
            match_row = None
            for row in rows:
                if int(row[0]) == eid:
                    match_row = row
                    break
            if match_row is None:
                raise ValueError(f"В таблице '{table_name}' запись с ID={eid} не найдена.")
            for idx, f in enumerate(fields):
                ph = str(f.get("placeholder") or "")
                if not ph:
                    continue
                value = match_row[idx + 1] if idx + 1 < len(match_row) else ""
                replacements[ph] = "" if value is None else str(value)
            continue
        raise ValueError(f"Некорректный тип таблицы: {applies_to}")

    _write_filled_pdf(template_path, output_path, replacements)
