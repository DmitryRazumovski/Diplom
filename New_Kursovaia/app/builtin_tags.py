from __future__ import annotations

from .models import APPLIES_REAL_ESTATE, APPLIES_USER, APPLIES_VEHICLE

BUILTIN_TAG_ROWS: list[tuple[str, str, str, str]] = [
    ("ФИО человека", "{Ext_User_FullName}", "Пользователь", APPLIES_USER),
    ("Дата рождения человека", "{Ext_User_BirthDate}", "Пользователь", APPLIES_USER),
    ("Серия паспорта человека", "{Ext_User_PassportSeries}", "Пользователь", APPLIES_USER),
    ("Номер паспорта человека", "{Ext_User_PassportNumber}", "Пользователь", APPLIES_USER),
    (
        "Дата выдачи паспорта человека",
        "{Ext_User_PassportIssuedDate}",
        "Пользователь",
        APPLIES_USER,
    ),
    (
        "Кем выдан паспорт человека",
        "{Ext_User_PassportIssuedBy}",
        "Пользователь",
        APPLIES_USER,
    ),
    ("Адрес человека", "{Ext_User_Address}", "Пользователь", APPLIES_USER),
    ("Телефон человека", "{Ext_User_Phone}", "Пользователь", APPLIES_USER),
    (
        "Место рождения человека",
        "{Ext_User_PlaceOfBirth}",
        "Пользователь",
        APPLIES_USER,
    ),
    ("ФИО (legacy)", "{BuyerName}", "Пользователь", APPLIES_USER),
    ("ФИО продавца (legacy)", "{SellerName}", "Пользователь", APPLIES_USER),
    ("Адрес недвижимости", "{PropertyAddress}", "Недвижимость", APPLIES_REAL_ESTATE),
    ("Площадь недвижимости", "{PropertyArea}", "Недвижимость", APPLIES_REAL_ESTATE),
    ("Жилая площадь", "{PropertyLivingArea}", "Недвижимость", APPLIES_REAL_ESTATE),
    ("Комнаты", "{PropertyRooms}", "Недвижимость", APPLIES_REAL_ESTATE),
    ("Этаж", "{PropertyFloor}", "Недвижимость", APPLIES_REAL_ESTATE),
    ("Всего этажей", "{PropertyTotalFloors}", "Недвижимость", APPLIES_REAL_ESTATE),
    ("Кадастровый номер", "{PropertyCadastralNumber}", "Недвижимость", APPLIES_REAL_ESTATE),
    ("Цена недвижимости", "{PropertyPrice}", "Недвижимость", APPLIES_REAL_ESTATE),
    ("ID продавца недвижимости", "{PropertySellerID}", "Недвижимость", APPLIES_REAL_ESTATE),
    ("ID покупателя недвижимости", "{PropertyBuyerID}", "Недвижимость", APPLIES_REAL_ESTATE),
    ("Дата регистрации", "{PropertyRegistryDate}", "Недвижимость", APPLIES_REAL_ESTATE),
    ("Дата выписки", "{PropertyExtractDate}", "Недвижимость", APPLIES_REAL_ESTATE),
    ("Номер выписки", "{PropertyExtractNumber}", "Недвижимость", APPLIES_REAL_ESTATE),
    (
        "Документ собственности",
        "{PropertyOwnershipDoc}",
        "Недвижимость",
        APPLIES_REAL_ESTATE,
    ),
    ("Марка и модель авто", "{VehicleBrandModel}", "Автомобиль", APPLIES_VEHICLE),
    ("Категория авто", "{VehicleCategory}", "Автомобиль", APPLIES_VEHICLE),
    ("Тип ПТС", "{VehicleTypePTS}", "Автомобиль", APPLIES_VEHICLE),
    ("Регномер", "{VehicleRegNumber}", "Автомобиль", APPLIES_VEHICLE),
    ("VIN", "{VehicleVIN}", "Автомобиль", APPLIES_VEHICLE),
    ("Год выпуска", "{VehicleYear}", "Автомобиль", APPLIES_VEHICLE),
    ("Двигатель", "{VehicleEngine}", "Автомобиль", APPLIES_VEHICLE),
    ("Шасси", "{VehicleChassis}", "Автомобиль", APPLIES_VEHICLE),
    ("Кузов", "{VehicleBody}", "Автомобиль", APPLIES_VEHICLE),
    ("Цвет", "{VehicleColor}", "Автомобиль", APPLIES_VEHICLE),
    ("Цена авто", "{VehiclePrice}", "Автомобиль", APPLIES_VEHICLE),
    ("Дата", "{Date}", "Общее", ""),
    ("Дата (новый формат)", "{Ext_Common_Date}", "Общее", ""),
]

_RESERVED_BY_SCOPE: dict[str, set[str]] = {
    APPLIES_USER: {
        row[1]
        for row in BUILTIN_TAG_ROWS
        if row[3] == APPLIES_USER and row[1].startswith("{Ext_User_")
    },
    APPLIES_REAL_ESTATE: {
        row[1]
        for row in BUILTIN_TAG_ROWS
        if row[3] == APPLIES_REAL_ESTATE
    }
    | {
        "{Ext_RealEstate_Address}",
        "{Ext_RealEstate_Area}",
        "{Ext_RealEstate_LivingArea}",
        "{Ext_RealEstate_Rooms}",
        "{Ext_RealEstate_Floor}",
        "{Ext_RealEstate_TotalFloors}",
        "{Ext_RealEstate_CadastralNumber}",
        "{Ext_RealEstate_Price}",
        "{Ext_RealEstate_SellerID}",
        "{Ext_RealEstate_BuyerID}",
        "{Ext_RealEstate_RegistryDate}",
        "{Ext_RealEstate_ExtractDate}",
        "{Ext_RealEstate_ExtractNumber}",
        "{Ext_RealEstate_OwnershipDoc}",
    },
    APPLIES_VEHICLE: {
        row[1]
        for row in BUILTIN_TAG_ROWS
        if row[3] == APPLIES_VEHICLE
    }
    | {
        "{Ext_Vehicle_BrandModel}",
        "{Ext_Vehicle_Category}",
        "{Ext_Vehicle_TypePTS}",
        "{Ext_Vehicle_RegNumber}",
        "{Ext_Vehicle_VIN}",
        "{Ext_Vehicle_Year}",
        "{Ext_Vehicle_Engine}",
        "{Ext_Vehicle_Chassis}",
        "{Ext_Vehicle_Body}",
        "{Ext_Vehicle_Color}",
        "{Ext_Vehicle_Price}",
    },
}


def reserved_entity_placeholders(applies_to: str) -> set[str]:
    return set(_RESERVED_BY_SCOPE.get(applies_to, ()))


def is_reserved_entity_field(applies_to: str, placeholder: str) -> bool:
    return placeholder in reserved_entity_placeholders(applies_to)


def list_builtin_tag_rows() -> list[tuple[str, str, str, str]]:
    return list(BUILTIN_TAG_ROWS)
