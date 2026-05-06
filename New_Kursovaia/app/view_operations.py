# view_operations.py — выборки для интерфейса
from sqlalchemy import select

from .database import session_scope
from .models import RealEstate, User, Vehicle


def get_all_users():
    with session_scope() as s:
        rows = s.execute(select(User.id, User.full_name, User.phone)).all()
    return [tuple(r) for r in rows]


def get_all_apartments():
    with session_scope() as s:
        rows = s.execute(select(RealEstate.id, RealEstate.address, RealEstate.price)).all()
    return [tuple(r) for r in rows]


def get_all_vehicles():
    with session_scope() as s:
        rows = s.execute(select(Vehicle.id, Vehicle.brand_model, Vehicle.price)).all()
    return [tuple(r) for r in rows]
