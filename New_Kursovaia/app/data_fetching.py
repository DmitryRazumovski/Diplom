# data_fetching.py — данные для генерации документов
from .database import session_scope
from .models import RealEstate, User, Vehicle


def get_user_data(user_id):
    with session_scope() as s:
        u = s.get(User, int(user_id))
        if not u:
            return None
        return u.as_document_tuple()


def get_apartment_data(apartment_id):
    with session_scope() as s:
        a = s.get(RealEstate, int(apartment_id))
        if not a:
            return None
        return a.as_document_tuple()


def get_vehicle_data(vehicle_id):
    with session_scope() as s:
        v = s.get(Vehicle, int(vehicle_id))
        if not v:
            return None
        return v.as_document_tuple()
