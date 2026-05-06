# models.py — ORM-слой (SQLAlchemy 2)
from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


# Область применения доп. поля (куда пишутся значения)
APPLIES_USER = "user"
APPLIES_REAL_ESTATE = "real_estate"
APPLIES_VEHICLE = "vehicle"


class TemplateField(Base):
    """Описание доп. плейсхолдера для Word (метка хранится в БД)."""

    __tablename__ = "template_fields"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    placeholder: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    applies_to: Mapped[str] = mapped_column(String(32), nullable=False)


class TemplateFieldValue(Base):
    """Значение доп. поля для конкретной записи (пользователь / квартира / авто)."""

    __tablename__ = "template_field_values"
    __table_args__ = (UniqueConstraint("field_id", "entity_id", name="uq_template_field_entity"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    field_id: Mapped[int] = mapped_column(ForeignKey("template_fields.id", ondelete="CASCADE"), nullable=False)
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    value: Mapped[str | None] = mapped_column(Text())


class TemplateTag(Base):
    """Метка конкретного шаблона документа."""

    __tablename__ = "template_tags"
    __table_args__ = (UniqueConstraint("template_name", "placeholder", name="uq_template_tag_name_placeholder"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    template_name: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    placeholder: Mapped[str] = mapped_column(String(128), nullable=False)
    applies_to: Mapped[str] = mapped_column(String(32), nullable=False)


class TemplateTagValue(Base):
    """Значение метки шаблона для конкретной записи сущности."""

    __tablename__ = "template_tag_values"
    __table_args__ = (UniqueConstraint("tag_id", "entity_id", name="uq_template_tag_entity"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tag_id: Mapped[int] = mapped_column(ForeignKey("template_tags.id", ondelete="CASCADE"), nullable=False)
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    value: Mapped[str | None] = mapped_column(Text())


class ContractType(Base):
    """Пользовательский тип договора для отдельной кнопки в UI."""

    __tablename__ = "contract_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    template_filename: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    applies_to: Mapped[str] = mapped_column(String(32), nullable=False)
    custom_table_name: Mapped[str | None] = mapped_column(String(128))
    unknown_tags_json: Mapped[str | None] = mapped_column(Text())


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    birth_date: Mapped[str | None] = mapped_column(String(32))
    passport_series: Mapped[str | None] = mapped_column(String(16))
    passport_number: Mapped[str | None] = mapped_column(String(32))
    passport_issued_date: Mapped[str | None] = mapped_column(String(32))
    passport_issued_by: Mapped[str | None] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(Text())
    phone: Mapped[str | None] = mapped_column(String(64))
    place_of_birth: Mapped[str | None] = mapped_column(String(255))

    def as_document_tuple(self) -> tuple:
        return (
            self.full_name,
            self.birth_date or "",
            self.passport_series or "",
            self.passport_number or "",
            self.passport_issued_date or "",
            self.passport_issued_by or "",
            self.address or "",
            self.phone or "",
            self.place_of_birth or "",
        )


class RealEstate(Base):
    __tablename__ = "real_estate"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    address: Mapped[str] = mapped_column(Text(), nullable=False)
    area: Mapped[str | None] = mapped_column(String(64))
    living_area: Mapped[str | None] = mapped_column(String(64))
    rooms: Mapped[str | None] = mapped_column(String(32))
    floor: Mapped[str | None] = mapped_column(String(32))
    total_floors: Mapped[str | None] = mapped_column(String(32))
    cadastral_number: Mapped[str | None] = mapped_column(String(64))
    price: Mapped[str | None] = mapped_column(String(64))
    seller_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    buyer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    registry_date: Mapped[str | None] = mapped_column(String(32))
    extract_date: Mapped[str | None] = mapped_column(String(32))
    extract_number: Mapped[str | None] = mapped_column(String(64))
    ownership_document: Mapped[str | None] = mapped_column(Text())

    def as_document_tuple(self) -> tuple:
        return (
            self.address,
            self.area or "",
            self.living_area or "",
            self.rooms or "",
            self.floor or "",
            self.total_floors or "",
            self.cadastral_number or "",
            self.price or "",
            str(self.seller_id),
            str(self.buyer_id) if self.buyer_id is not None else "",
            self.registry_date or "",
            self.extract_date or "",
            self.extract_number or "",
            self.ownership_document or "",
        )


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    brand_model: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str | None] = mapped_column(String(32))
    type_pts: Mapped[str | None] = mapped_column(String(32))
    reg_number: Mapped[str | None] = mapped_column(String(32))
    vin: Mapped[str | None] = mapped_column(String(64))
    year: Mapped[str | None] = mapped_column(String(16))
    engine: Mapped[str | None] = mapped_column(String(64))
    chassis: Mapped[str | None] = mapped_column(String(64))
    body: Mapped[str | None] = mapped_column(String(64))
    color: Mapped[str | None] = mapped_column(String(64))
    price: Mapped[str | None] = mapped_column(String(64))
    seller_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    buyer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    passport_series: Mapped[str | None] = mapped_column(String(32))
    passport_number: Mapped[str | None] = mapped_column(String(32))
    passport_issued_by: Mapped[str | None] = mapped_column(String(255))
    registration_series: Mapped[str | None] = mapped_column(String(32))
    registration_number: Mapped[str | None] = mapped_column(String(32))
    registration_issued_by: Mapped[str | None] = mapped_column(String(255))

    def as_document_tuple(self) -> tuple:
        return (
            self.brand_model,
            self.category or "",
            self.type_pts or "",
            self.reg_number or "",
            self.vin or "",
            self.year or "",
            self.engine or "",
            self.chassis or "",
            self.body or "",
            self.color or "",
            self.price or "",
            str(self.seller_id),
            str(self.buyer_id) if self.buyer_id is not None else "",
            self.passport_series or "",
            self.passport_number or "",
            self.passport_issued_by or "",
            self.registration_series or "",
            self.registration_number or "",
            self.registration_issued_by or "",
        )
