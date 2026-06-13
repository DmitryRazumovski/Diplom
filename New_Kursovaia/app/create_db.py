from .database import database_backend, safe_database_url, init_db
from .template_paths import ensure_default_templates


def create_database():
    print(
        "Подключение к БД: backend={} url={}".format(
            database_backend(), safe_database_url()
        )
    )
    init_db()
    ensure_default_templates()
    print(
        "База данных готова: таблицы созданы, при необходимости добавлены демо-записи."
    )
    print(
        "Шаблоны Word: при отсутствии файлов в папке template созданы заготовки .docx."
    )
