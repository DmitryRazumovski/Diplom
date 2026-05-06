# New_Kursovaia

Приложение для заполнения шаблонов договоров на основе данных из БД.

## Текущая структура (аккуратный вид)

- `requirements.txt` — зависимости проекта.
- `template/` — шаблоны `.docx` для документов.
- `data/` — локальная SQLite и логи.
- `app/` — код приложения.
- `main.py`, `create_db.py` — точки входа.

## Быстрый запуск

1. Установка зависимостей:

```bash
pip install -r requirements.txt
```

2. Инициализация БД и шаблонов:

```bash
python create_db.py
```

3. Запуск GUI:

```bash
python main.py
```

## База данных

- Используется только `SQLite` в `data/app.db`.
