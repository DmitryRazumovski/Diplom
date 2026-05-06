# add_operations.py — добавление записей через ORM
from __future__ import annotations

from .database import session_scope
from .models import RealEstate, User, Vehicle
from sqlalchemy.exc import IntegrityError
from .validation import clean_optional, clean_text, validate_date_or_empty, validate_phone_or_empty


def _optional_int(value) -> int | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    return int(s)


def add_user(
    name,
    birth_date,
    passport_series,
    passport_number,
    passport_issued_date,
    passport_issued_by,
    address,
    phone,
    place_of_birth,
):
    try:
        if not clean_text(name, max_len=255):
            return False, "Поле ФИО обязательно."
        for value, label in (
            (birth_date, "Дата рождения"),
            (passport_issued_date, "Дата выдачи паспорта"),
        ):
            ok, msg = validate_date_or_empty(value, label)
            if not ok:
                return False, msg
        ok, msg = validate_phone_or_empty(phone)
        if not ok:
            return False, msg
        with session_scope() as s:
            s.add(
                User(
                    full_name=clean_text(name, max_len=255),
                    birth_date=clean_optional(birth_date, max_len=32),
                    passport_series=clean_optional(passport_series, max_len=16),
                    passport_number=clean_optional(passport_number, max_len=32),
                    passport_issued_date=clean_optional(passport_issued_date, max_len=32),
                    passport_issued_by=clean_optional(passport_issued_by, max_len=255),
                    address=clean_optional(address, max_len=2000),
                    phone=clean_optional(phone, max_len=64),
                    place_of_birth=clean_optional(place_of_birth, max_len=255),
                )
            )
        return True, "Пользователь успешно добавлен."
    except IntegrityError as e:
        return False, f"Ошибка целостности данных: {e}"
    except Exception as e:
        return False, f"Ошибка: {e}"


def add_apartment(
    address,
    area,
    living_area,
    rooms,
    floor,
    total_floors,
    cadastral_number,
    price,
    seller_id,
    buyer_id,
    registry_date,
    extract_date,
    extract_number,
    ownership_doc,
):
    try:
        sid = _optional_int(seller_id)
        if sid is None:
            return False, "Укажите корректный ID продавца (пользователь из базы)."
        bid = _optional_int(buyer_id)
        for value, label in ((registry_date, "Дата регистрации"), (extract_date, "Дата выписки")):
            ok, msg = validate_date_or_empty(value, label)
            if not ok:
                return False, msg
        with session_scope() as s:
            s.add(
                RealEstate(
                    address=clean_text(address, max_len=2000) or "—",
                    area=clean_optional(area, max_len=64),
                    living_area=clean_optional(living_area, max_len=64),
                    rooms=clean_optional(rooms, max_len=32),
                    floor=clean_optional(floor, max_len=32),
                    total_floors=clean_optional(total_floors, max_len=32),
                    cadastral_number=clean_optional(cadastral_number, max_len=64),
                    price=clean_optional(price, max_len=64),
                    seller_id=sid,
                    buyer_id=bid,
                    registry_date=clean_optional(registry_date, max_len=32),
                    extract_date=clean_optional(extract_date, max_len=32),
                    extract_number=clean_optional(extract_number, max_len=64),
                    ownership_document=clean_optional(ownership_doc, max_len=2000),
                )
            )
        return True, "Недвижимость успешно добавлена."
    except IntegrityError as e:
        return False, "ID продавца или покупателя не найден в таблице пользователей. Проверьте внешние ключи."
    except Exception as e:
        return False, f"Ошибка: {e}"


def add_vehicle(
    brand_model,
    category,
    type_pts,
    reg_number,
    vin,
    year,
    engine,
    chassis,
    body,
    color,
    price,
    seller_id,
    buyer_id,
    passport_series,
    passport_number,
    passport_issued_by,
    reg_series,
    reg_num,
    reg_issued_by,
):
    try:
        sid = _optional_int(seller_id)
        if sid is None:
            return False, "Укажите корректный ID продавца (пользователь из базы)."
        bid = _optional_int(buyer_id)
        with session_scope() as s:
            s.add(
                Vehicle(
                    brand_model=clean_text(brand_model, max_len=255) or "—",
                    category=clean_optional(category, max_len=32),
                    type_pts=clean_optional(type_pts, max_len=32),
                    reg_number=clean_optional(reg_number, max_len=32),
                    vin=clean_optional(vin, max_len=64),
                    year=clean_optional(year, max_len=16),
                    engine=clean_optional(engine, max_len=64),
                    chassis=clean_optional(chassis, max_len=64),
                    body=clean_optional(body, max_len=64),
                    color=clean_optional(color, max_len=64),
                    price=clean_optional(price, max_len=64),
                    seller_id=sid,
                    buyer_id=bid,
                    passport_series=clean_optional(passport_series, max_len=32),
                    passport_number=clean_optional(passport_number, max_len=32),
                    passport_issued_by=clean_optional(passport_issued_by, max_len=255),
                    registration_series=clean_optional(reg_series, max_len=32),
                    registration_number=clean_optional(reg_num, max_len=32),
                    registration_issued_by=clean_optional(reg_issued_by, max_len=255),
                )
            )
        return True, "Автомобиль успешно добавлен."
    except IntegrityError:
        return False, "ID продавца или покупателя не найден в таблице пользователей. Проверьте внешние ключи."
    except Exception as e:
        return False, f"Ошибка: {e}"


def get_user_by_id(user_id: int):
    with session_scope() as s:
        u = s.get(User, int(user_id))
        if not u:
            return None
        return {
            "name": u.full_name or "",
            "birth_date": u.birth_date or "",
            "passport_series": u.passport_series or "",
            "passport_number": u.passport_number or "",
            "passport_issued_date": u.passport_issued_date or "",
            "passport_issued_by": u.passport_issued_by or "",
            "address": u.address or "",
            "phone": u.phone or "",
            "place_of_birth": u.place_of_birth or "",
        }


def get_apartment_by_id(apartment_id: int):
    with session_scope() as s:
        a = s.get(RealEstate, int(apartment_id))
        if not a:
            return None
        return {
            "address": a.address or "",
            "area": a.area or "",
            "living_area": a.living_area or "",
            "rooms": a.rooms or "",
            "floor": a.floor or "",
            "total_floors": a.total_floors or "",
            "cadastral_number": a.cadastral_number or "",
            "price": a.price or "",
            "seller_id": str(a.seller_id) if a.seller_id is not None else "",
            "buyer_id": str(a.buyer_id) if a.buyer_id is not None else "",
            "registry_date": a.registry_date or "",
            "extract_date": a.extract_date or "",
            "extract_number": a.extract_number or "",
            "ownership_doc": a.ownership_document or "",
        }


def get_vehicle_by_id(vehicle_id: int):
    with session_scope() as s:
        v = s.get(Vehicle, int(vehicle_id))
        if not v:
            return None
        return {
            "brand_model": v.brand_model or "",
            "category": v.category or "",
            "type_pts": v.type_pts or "",
            "reg_number": v.reg_number or "",
            "vin": v.vin or "",
            "year": v.year or "",
            "engine": v.engine or "",
            "chassis": v.chassis or "",
            "body": v.body or "",
            "color": v.color or "",
            "price": v.price or "",
            "seller_id": str(v.seller_id) if v.seller_id is not None else "",
            "buyer_id": str(v.buyer_id) if v.buyer_id is not None else "",
            "passport_series": v.passport_series or "",
            "passport_number": v.passport_number or "",
            "passport_issued_by": v.passport_issued_by or "",
            "reg_series": v.registration_series or "",
            "reg_num": v.registration_number or "",
            "reg_issued_by": v.registration_issued_by or "",
        }


def update_user(user_id: int, **data):
    try:
        if not clean_text(data.get("name"), max_len=255):
            return False, "Поле ФИО обязательно."
        for value, label in (
            (data.get("birth_date"), "Дата рождения"),
            (data.get("passport_issued_date"), "Дата выдачи паспорта"),
        ):
            ok, msg = validate_date_or_empty(value, label)
            if not ok:
                return False, msg
        ok, msg = validate_phone_or_empty(data.get("phone"))
        if not ok:
            return False, msg
        with session_scope() as s:
            u = s.get(User, int(user_id))
            if not u:
                return False, "Пользователь не найден."
            u.full_name = clean_text(data.get("name"), max_len=255) or "—"
            u.birth_date = clean_optional(data.get("birth_date"), max_len=32)
            u.passport_series = clean_optional(data.get("passport_series"), max_len=16)
            u.passport_number = clean_optional(data.get("passport_number"), max_len=32)
            u.passport_issued_date = clean_optional(data.get("passport_issued_date"), max_len=32)
            u.passport_issued_by = clean_optional(data.get("passport_issued_by"), max_len=255)
            u.address = clean_optional(data.get("address"), max_len=2000)
            u.phone = clean_optional(data.get("phone"), max_len=64)
            u.place_of_birth = clean_optional(data.get("place_of_birth"), max_len=255)
        return True, "Пользователь обновлён."
    except Exception as e:
        return False, f"Ошибка: {e}"


def update_apartment(apartment_id: int, **data):
    try:
        sid = _optional_int(data.get("seller_id"))
        if sid is None:
            return False, "Укажите корректный ID продавца."
        bid = _optional_int(data.get("buyer_id"))
        for value, label in ((data.get("registry_date"), "Дата регистрации"), (data.get("extract_date"), "Дата выписки")):
            ok, msg = validate_date_or_empty(value, label)
            if not ok:
                return False, msg
        with session_scope() as s:
            a = s.get(RealEstate, int(apartment_id))
            if not a:
                return False, "Объект недвижимости не найден."
            a.address = clean_text(data.get("address"), max_len=2000) or "—"
            a.area = clean_optional(data.get("area"), max_len=64)
            a.living_area = clean_optional(data.get("living_area"), max_len=64)
            a.rooms = clean_optional(data.get("rooms"), max_len=32)
            a.floor = clean_optional(data.get("floor"), max_len=32)
            a.total_floors = clean_optional(data.get("total_floors"), max_len=32)
            a.cadastral_number = clean_optional(data.get("cadastral_number"), max_len=64)
            a.price = clean_optional(data.get("price"), max_len=64)
            a.seller_id = sid
            a.buyer_id = bid
            a.registry_date = clean_optional(data.get("registry_date"), max_len=32)
            a.extract_date = clean_optional(data.get("extract_date"), max_len=32)
            a.extract_number = clean_optional(data.get("extract_number"), max_len=64)
            a.ownership_document = clean_optional(data.get("ownership_doc"), max_len=2000)
        return True, "Объект недвижимости обновлён."
    except IntegrityError:
        return False, "ID продавца или покупателя не найден в таблице пользователей."
    except Exception as e:
        return False, f"Ошибка: {e}"


def update_vehicle(vehicle_id: int, **data):
    try:
        sid = _optional_int(data.get("seller_id"))
        if sid is None:
            return False, "Укажите корректный ID продавца."
        bid = _optional_int(data.get("buyer_id"))
        with session_scope() as s:
            v = s.get(Vehicle, int(vehicle_id))
            if not v:
                return False, "Автомобиль не найден."
            v.brand_model = clean_text(data.get("brand_model"), max_len=255) or "—"
            v.category = clean_optional(data.get("category"), max_len=32)
            v.type_pts = clean_optional(data.get("type_pts"), max_len=32)
            v.reg_number = clean_optional(data.get("reg_number"), max_len=32)
            v.vin = clean_optional(data.get("vin"), max_len=64)
            v.year = clean_optional(data.get("year"), max_len=16)
            v.engine = clean_optional(data.get("engine"), max_len=64)
            v.chassis = clean_optional(data.get("chassis"), max_len=64)
            v.body = clean_optional(data.get("body"), max_len=64)
            v.color = clean_optional(data.get("color"), max_len=64)
            v.price = clean_optional(data.get("price"), max_len=64)
            v.seller_id = sid
            v.buyer_id = bid
            v.passport_series = clean_optional(data.get("passport_series"), max_len=32)
            v.passport_number = clean_optional(data.get("passport_number"), max_len=32)
            v.passport_issued_by = clean_optional(data.get("passport_issued_by"), max_len=255)
            v.registration_series = clean_optional(data.get("reg_series"), max_len=32)
            v.registration_number = clean_optional(data.get("reg_num"), max_len=32)
            v.registration_issued_by = clean_optional(data.get("reg_issued_by"), max_len=255)
        return True, "Автомобиль обновлён."
    except IntegrityError:
        return False, "ID продавца или покупателя не найден в таблице пользователей."
    except Exception as e:
        return False, f"Ошибка: {e}"


def delete_entity(entity_type: str, entity_id: int):
    try:
        with session_scope() as s:
            if entity_type == "users":
                item = s.get(User, int(entity_id))
                label = "Пользователь"
            elif entity_type == "apartments":
                item = s.get(RealEstate, int(entity_id))
                label = "Объект недвижимости"
            elif entity_type == "vehicles":
                item = s.get(Vehicle, int(entity_id))
                label = "Автомобиль"
            else:
                return False, "Неизвестный тип сущности."

            if not item:
                return False, "Запись не найдена."
            s.delete(item)
        return True, f"{label} удалён."
    except IntegrityError:
        return False, "Невозможно удалить запись из-за связанных данных."
    except Exception as e:
        return False, f"Ошибка: {e}"
