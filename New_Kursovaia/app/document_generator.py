# document_generator.py — заполнение шаблонов Word данными из БД
import os
import re
import tempfile
import time

from docx import Document

from .database import logger
from .custom_table_operations import list_custom_tables, list_rows
from .data_fetching import get_apartment_data, get_user_data, get_vehicle_data
from .helpers import get_current_date
from .models import APPLIES_REAL_ESTATE, APPLIES_USER, APPLIES_VEHICLE
from .template_field_operations import custom_replacements_for
from .docx_text_ops import (
    iter_all_paragraphs,
    replace_all_keys_in_paragraph,
    replace_each_key_once_in_paragraph,
)

# Метки в фигурных скобках: латиница, кириллица, цифры, подчёркивание (без перевода строки внутри)
_PLACEHOLDER_RE = re.compile(r"\{[^}\r\n]+\}")


def _merge_custom_fields(replacements: dict, *entity_pairs: tuple[str, int]) -> None:
    replacements.update(custom_replacements_for(list(entity_pairs)))


def _add_aliases(replacements: dict, aliases: dict[str, str]) -> None:
    """Добавляет алиасы меток нового формата, если исходная метка уже есть."""
    for old_tag, new_tag in aliases.items():
        if old_tag in replacements:
            replacements[new_tag] = replacements[old_tag]


def _replace_in_document(doc: Document, replacements: dict) -> None:
    for paragraph in iter_all_paragraphs(doc):
        replace_all_keys_in_paragraph(paragraph, replacements)


def _replace_once_in_document(doc: Document, replacements: dict) -> None:
    """
    Для каждой метки заменяет только первое найденное вхождение в документе.
    Нужно для сценария, когда один и тот же плейсхолдер используется
    несколько раз и должен заполняться разными сущностями по очереди.
    """
    if not replacements:
        return
    done = {k: False for k in replacements.keys()}
    for paragraph in iter_all_paragraphs(doc):
        while replace_each_key_once_in_paragraph(paragraph, replacements, done):
            pass


def _validate_no_unresolved_placeholders(doc: Document) -> None:
    unresolved: set[str] = set()
    for paragraph in iter_all_paragraphs(doc):
        unresolved.update(_PLACEHOLDER_RE.findall(paragraph.text or ""))
    if unresolved:
        shown = ", ".join(sorted(unresolved)[:15])
        raise ValueError(
            "В шаблоне есть некорректные или неподдерживаемые метки: "
            f"{shown}. Проверьте имена меток и наличие значений в базе."
        )


def _save_atomic(doc: Document, output_path: str) -> None:
    out_dir = os.path.dirname(os.path.abspath(output_path)) or "."
    fd, temp_path = tempfile.mkstemp(suffix=".docx", dir=out_dir)
    os.close(fd)
    try:
        doc.save(temp_path)
        os.replace(temp_path, output_path)
    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass


def fill_re_apartment_template(buyer_id, seller_id, apartment_id, template_path, output_path):
    started = time.perf_counter()
    buyer = get_user_data(buyer_id)
    seller = get_user_data(seller_id)
    apt = get_apartment_data(apartment_id)

    if not buyer:
        raise ValueError(f"Покупатель с ID={buyer_id} не найден в базе.")
    if not seller:
        raise ValueError(f"Продавец с ID={seller_id} не найден в базе.")
    if not apt:
        raise ValueError(f"Объект недвижимости с ID={apartment_id} не найден.")

    doc = Document(template_path)
    date = get_current_date()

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
        "{Date}": date,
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
    _replace_in_document(doc, replacements)
    _validate_no_unresolved_placeholders(doc)
    _save_atomic(doc, output_path)
    logger.info("Сформирован документ apartment за %.3f c", time.perf_counter() - started)


def fill_vehicle_template(buyer_id, seller_id, vehicle_id, template_path, output_path):
    started = time.perf_counter()
    buyer = get_user_data(buyer_id)
    seller = get_user_data(seller_id)
    vehicle = get_vehicle_data(vehicle_id)

    if not buyer:
        raise ValueError(f"Покупатель с ID={buyer_id} не найден в базе.")
    if not seller:
        raise ValueError(f"Продавец с ID={seller_id} не найден в базе.")
    if not vehicle:
        raise ValueError(f"Автомобиль с ID={vehicle_id} не найден.")

    doc = Document(template_path)
    date = get_current_date()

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
        "{Date}": date,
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
    _replace_in_document(doc, replacements)
    _validate_no_unresolved_placeholders(doc)
    _save_atomic(doc, output_path)
    logger.info("Сформирован документ vehicle за %.3f c", time.perf_counter() - started)


def fill_custom_template(
    applies_to: str,
    entity_id: int,
    template_path: str,
    output_path: str,
):
    """Генерация произвольного договора по одной записи (пользователь/недвижимость/авто)."""
    started = time.perf_counter()
    entity_id = int(entity_id)
    if applies_to == APPLIES_USER:
        entity = get_user_data(entity_id)
        entity_label = "пользователь"
    elif applies_to == APPLIES_REAL_ESTATE:
        entity = get_apartment_data(entity_id)
        entity_label = "объект недвижимости"
    elif applies_to == APPLIES_VEHICLE:
        entity = get_vehicle_data(entity_id)
        entity_label = "автомобиль"
    else:
        raise ValueError("Некорректный тип сущности для генерации.")

    if not entity:
        raise ValueError(f"Выбранная запись ({entity_label}, ID={entity_id}) не найдена в базе.")

    doc = Document(template_path)
    replacements = {"{Date}": get_current_date()}
    _merge_custom_fields(replacements, (applies_to, entity_id))
    _add_aliases(replacements, {"{Date}": "{Ext_Common_Date}"})
    _replace_in_document(doc, replacements)
    _validate_no_unresolved_placeholders(doc)
    _save_atomic(doc, output_path)
    logger.info("Сформирован документ custom[%s] за %.3f c", applies_to, time.perf_counter() - started)


def detect_scope_for_entity_id(entity_id: int) -> str:
    """Автоопределение области по существованию ID в таблицах."""
    eid = int(entity_id)
    matches: list[str] = []
    if get_user_data(eid):
        matches.append(APPLIES_USER)
    if get_apartment_data(eid):
        matches.append(APPLIES_REAL_ESTATE)
    if get_vehicle_data(eid):
        matches.append(APPLIES_VEHICLE)

    if len(matches) == 1:
        return matches[0]
    if len(matches) == 0:
        raise ValueError(f"ID={eid} не найден ни в пользователях, ни в недвижимости, ни в автомобилях.")
    raise ValueError(
        f"ID={eid} найден сразу в нескольких типах записей ({', '.join(matches)}). "
        "Используйте кнопку конкретного договора, где тип фиксирован."
    )


def fill_template_for_sources(
    source_pairs: list[tuple[str, int]],
    template_path: str,
    output_path: str,
):
    """
    Заполняет произвольный шаблон по выбранным источникам данных.
    source_pairs: список (applies_to, entity_id), где applies_to может быть:
      - user / real_estate / vehicle
      - custom:<table_name>
    """
    started = time.perf_counter()
    if not source_pairs:
        raise ValueError("Выберите хотя бы одну таблицу и укажите ID записи.")

    custom_tables = {table_name: fields for _tid, _title, table_name, fields in list_custom_tables()}
    doc = Document(template_path)
    # Дата заполняется глобально во всех вхождениях сразу.
    date_replacements: dict[str, str] = {"{Date}": get_current_date(), "{Ext_Common_Date}": get_current_date()}
    _replace_in_document(doc, date_replacements)

    for applies_to, entity_id in source_pairs:
        eid = int(entity_id)
        source_replacements: dict[str, str] = {}
        if applies_to == APPLIES_USER:
            if not get_user_data(eid):
                raise ValueError(f"Пользователь с ID={eid} не найден.")
            _merge_custom_fields(source_replacements, (APPLIES_USER, eid))
            _replace_once_in_document(doc, source_replacements)
            continue
        if applies_to == APPLIES_REAL_ESTATE:
            if not get_apartment_data(eid):
                raise ValueError(f"Недвижимость с ID={eid} не найдена.")
            _merge_custom_fields(source_replacements, (APPLIES_REAL_ESTATE, eid))
            _replace_once_in_document(doc, source_replacements)
            continue
        if applies_to == APPLIES_VEHICLE:
            if not get_vehicle_data(eid):
                raise ValueError(f"Автомобиль с ID={eid} не найден.")
            _merge_custom_fields(source_replacements, (APPLIES_VEHICLE, eid))
            _replace_once_in_document(doc, source_replacements)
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
                source_replacements[ph] = "" if value is None else str(value)
            _replace_once_in_document(doc, source_replacements)
            continue

        raise ValueError(f"Некорректный тип таблицы: {applies_to}")

    _validate_no_unresolved_placeholders(doc)
    _save_atomic(doc, output_path)
    logger.info("Сформирован документ selected-sources за %.3f c", time.perf_counter() - started)
