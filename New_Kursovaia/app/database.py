# database.py — подключение к СУБД, сессии, создание схемы
from __future__ import annotations

import logging
import re
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlparse, urlunparse

from sqlalchemy import create_engine, event, func, inspect, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


def _project_root() -> Path:
    p = Path(__file__).resolve().parent
    for parent in [p, *p.parents]:
        if (parent / "requirements.txt").is_file():
            return parent
    return Path(__file__).resolve().parent


_PROJECT_ROOT = _project_root()
_DATA_DIR = _PROJECT_ROOT / "data"
_DEFAULT_SQLITE = _DATA_DIR / "app.db"
_LOG_FILE = _DATA_DIR / "app.log"

_DATA_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    filename=str(_LOG_FILE),
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("app")


def _default_sqlite_url() -> str:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{_DEFAULT_SQLITE.as_posix()}"


def embedded_sqlite_url() -> str:
    """URL встроенной локальной SQLite (data/app.db)."""
    return _default_sqlite_url()


def _resolve_database_url() -> str:
    from .settings_store import get_database_url

    u = get_database_url()
    if u and str(u).strip():
        return str(u).strip()
    return _default_sqlite_url()


def _mask_database_url(url: str) -> str:
    if not url or "@" not in url:
        return url
    try:
        p = urlparse(url)
        if not p.password and "@" in url and "://" in url:
            return re.sub(r":([^:/@]+)@", r":***@", url, count=1)
        if p.password:
            user = p.username or ""
            host = p.hostname or ""
            if p.port:
                host = f"{host}:{p.port}"
            netloc = f"{user}:***@{host}" if user else f"***@{host}"
            return urlunparse((p.scheme, netloc, p.path or "", p.params, p.query, p.fragment))
    except Exception:
        pass
    return url


def safe_database_url() -> str:
    return _mask_database_url(_resolve_database_url())


def database_url() -> str:
    return _resolve_database_url()


def database_backend() -> str:
    try:
        return engine.dialect.name
    except Exception:
        return "unknown"


def _create_engine_instance(url: str) -> Engine:
    kwargs: dict = {"echo": False, "pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    eng = create_engine(url, **kwargs)

    if eng.dialect.name == "sqlite":

        @event.listens_for(eng, "connect")
        def _sqlite_fk(dbapi_connection, _connection_record):
            cur = dbapi_connection.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.execute("PRAGMA busy_timeout=5000")
            cur.close()

    return eng


engine: Engine = _create_engine_instance(_resolve_database_url())
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
logger.info("Используется БД backend=%s url=%s", database_backend(), safe_database_url())


def reload_database(url: str | None = None) -> None:
    """
    Пересоздаёт engine и SessionLocal.
    Если url is None — URL берётся из настроек (или локальный SQLite по умолчанию).
    """
    global engine, SessionLocal
    if url is not None:
        target = url.strip()
        if not target:
            target = _default_sqlite_url()
    else:
        target = _resolve_database_url()
    try:
        engine.dispose()
    except Exception:
        logger.exception("Ошибка при dispose старого engine")
    engine = _create_engine_instance(target)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    logger.info("Переподключение БД backend=%s url=%s", database_backend(), safe_database_url())


@contextmanager
def session_scope() -> Session:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        logger.exception("Ошибка транзакции БД")
        raise
    finally:
        session.close()


def init_db() -> None:
    """Создаёт таблицы; при пустых users заполняет демо-данными."""
    from .models import Base, RealEstate, User, Vehicle

    Base.metadata.create_all(bind=engine)
    _ensure_schema_evolution()
    with session_scope() as s:
        n = s.scalar(select(func.count()).select_from(User))
        if n == 0:
            _seed_initial_data(s)


def test_database_connection(url: str) -> tuple[bool, str]:
    """Проверяет доступность БД по URL (без смены текущего подключения приложения)."""
    test_eng = _create_engine_instance(url.strip())
    try:
        with test_eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "Подключение успешно."
    except Exception as e:
        return False, str(e)
    finally:
        test_eng.dispose()


def _ensure_schema_evolution() -> None:
    """Лёгкие миграции без Alembic для уже существующей БД."""
    insp = inspect(engine)
    if "contract_types" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("contract_types")}
    stmts: list[str] = []
    if "custom_table_name" not in cols:
        stmts.append("ALTER TABLE contract_types ADD COLUMN custom_table_name VARCHAR(128)")
    if "unknown_tags_json" not in cols:
        stmts.append("ALTER TABLE contract_types ADD COLUMN unknown_tags_json TEXT")
    if not stmts:
        pass
    with engine.begin() as conn:
        for stmt in stmts:
            conn.execute(text(stmt))
        _migrate_legacy_template_fields(conn, insp)


def _migrate_legacy_template_fields(conn, insp) -> None:
    tables = set(insp.get_table_names())
    if not {"template_fields", "template_field_values", "template_tags", "template_tag_values"}.issubset(tables):
        return
    cnt_new = conn.execute(text("SELECT COUNT(*) FROM template_tags")).scalar() or 0
    if int(cnt_new) > 0:
        return
    conn.execute(
        text(
            """
            INSERT INTO template_tags (template_name, display_name, placeholder, applies_to)
            SELECT '__global__', display_name, placeholder, applies_to
            FROM template_fields
            """
        )
    )
    conn.execute(
        text(
            """
            INSERT INTO template_tag_values (tag_id, entity_id, value)
            SELECT tt.id, tfv.entity_id, tfv.value
            FROM template_field_values tfv
            JOIN template_fields tf ON tf.id = tfv.field_id
            JOIN template_tags tt ON tt.template_name='__global__' AND tt.placeholder=tf.placeholder
            """
        )
    )


def _seed_initial_data(s: Session) -> None:
    from .models import RealEstate, User, Vehicle

    u1 = User(
        full_name="Иван Казаков",
        birth_date="1980-05-15",
        passport_series="1234",
        passport_number="567890",
        passport_issued_date="2000-10-20",
        passport_issued_by="ОВД г. Москвы",
        address="Москва, ул. Ленина 1",
        phone="+79161234567",
        place_of_birth="Москва",
    )
    u2 = User(
        full_name="Никита Филипенко",
        birth_date="1990-07-22",
        passport_series="4321",
        passport_number="098765",
        passport_issued_date="2010-05-10",
        passport_issued_by="ОВД г. Санкт-Петербурга",
        address="СПб, Невский пр. 50",
        phone="+79219876543",
        place_of_birth="Санкт-Петербург",
    )
    u3 = User(
        full_name="Егор Хохлов",
        birth_date="1975-12-01",
        passport_series="1122",
        passport_number="334455",
        passport_issued_date="1995-03-15",
        passport_issued_by="ОВД г. Екатеринбурга",
        address="Екатеринбург, ул. Мира 10",
        phone="+79031234567",
        place_of_birth="Екатеринбург",
    )
    s.add_all([u1, u2, u3])
    s.flush()

    s.add_all(
        [
            RealEstate(
                address="Москва, ул. Пушкина 10",
                area="75.5",
                living_area="50.0",
                rooms="3",
                floor="5",
                total_floors="9",
                cadastral_number="CN123456",
                price="5000000",
                seller_id=u1.id,
                buyer_id=None,
                registry_date="2023-01-10",
                extract_date="2023-01-15",
                extract_number="EX123",
                ownership_document="Свидетельство о собственности 123",
            ),
            RealEstate(
                address="СПб, ул. Достоевского 5",
                area="45.0",
                living_area="30.0",
                rooms="2",
                floor="3",
                total_floors="5",
                cadastral_number="CN654321",
                price="3000000",
                seller_id=u2.id,
                buyer_id=u3.id,
                registry_date="2023-02-20",
                extract_date="2023-02-25",
                extract_number="EX456",
                ownership_document="Договор купли-продажи 456",
            ),
            RealEstate(
                address="Екатеринбург, ул. Маяковского 15",
                area="60.0",
                living_area="45.0",
                rooms="4",
                floor="2",
                total_floors="5",
                cadastral_number="CN789012",
                price="4000000",
                seller_id=u3.id,
                buyer_id=None,
                registry_date="2023-03-05",
                extract_date="2023-03-10",
                extract_number="EX789",
                ownership_document="Свидетельство о наследстве 789",
            ),
        ]
    )

    s.add_all(
        [
            Vehicle(
                brand_model="Toyota Camry",
                category="B",
                type_pts="ПТС",
                reg_number="А123ВС77",
                vin="VIN1234567890",
                year="2018",
                engine="2.5L",
                chassis="CH123",
                body="BODY123",
                color="Черный",
                price="2500000",
                seller_id=u1.id,
                buyer_id=None,
                passport_series="PS123",
                passport_number="PN456",
                passport_issued_by="ГИБДД Москвы",
                registration_series="RS456",
                registration_number="RN789",
                registration_issued_by="ГИБДД Москвы",
            ),
            Vehicle(
                brand_model="Lada Vesta",
                category="B",
                type_pts="ПТС",
                reg_number="О777ОО77",
                vin="VIN0987654321",
                year="2020",
                engine="1.6L",
                chassis="CH456",
                body="BODY456",
                color="Белый",
                price="1500000",
                seller_id=u2.id,
                buyer_id=u3.id,
                passport_series="PS789",
                passport_number="PN012",
                passport_issued_by="ГИБДД СПб",
                registration_series="RS012",
                registration_number="RN345",
                registration_issued_by="ГИБДД СПб",
            ),
            Vehicle(
                brand_model="Kia Rio",
                category="B",
                type_pts="ПТС",
                reg_number="Е321КХ77",
                vin="VIN1122334455",
                year="2019",
                engine="1.4L",
                chassis="CH789",
                body="BODY789",
                color="Серый",
                price="1800000",
                seller_id=u3.id,
                buyer_id=None,
                passport_series="PS345",
                passport_number="PN678",
                passport_issued_by="ГИБДД Екатеринбурга",
                registration_series="RS678",
                registration_number="RN901",
                registration_issued_by="ГИБДД Екатеринбурга",
            ),
        ]
    )
