import sys
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from .add_operations import (
    add_apartment,
    add_user,
    add_vehicle,
    delete_entity,
    get_apartment_by_id,
    get_user_by_id,
    get_vehicle_by_id,
    update_apartment,
    update_user,
    update_vehicle,
)
from .view_operations import get_all_users, get_all_apartments, get_all_vehicles
from .document_generator import (
    fill_template_for_sources,
    fill_re_apartment_template,
    fill_vehicle_template,
)
from .pdf_template_generator import (
    fill_template_for_sources_pdf,
    fill_re_apartment_pdf_template,
    fill_vehicle_pdf_template,
    pymupdf_available,
)
from .helpers import convert_docx_to_pdf
from .models import APPLIES_REAL_ESTATE, APPLIES_USER, APPLIES_VEHICLE

from .template_paths import (
    default_template_path,
    expected_template_path,
    resolve_contract_template_path,
    template_dir,
)
from .template_management import (
    create_empty_template,
    delete_template,
    import_template,
    list_templates,
    rename_template,
)
from .template_field_operations import (
    APPLIES_LABELS,
    add_template_field,
    delete_template_field,
    get_editor_rows,
    list_template_fields,
    save_entity_field_values,
)
from .custom_table_operations import (
    create_custom_table,
    delete_custom_table,
    delete_row as delete_custom_row,
    insert_row as insert_custom_row,
    list_custom_tables,
    list_rows as list_custom_rows,
    update_row as update_custom_row,
)
from .contract_type_operations import (
    add_contract_type,
    delete_contract_type,
    list_contract_types,
)
from .builtin_tags import list_builtin_tag_rows
from .validation import validate_positive_int_str
from pathlib import Path
from urllib.parse import quote_plus

from .database import (
    embedded_sqlite_url,
    init_db,
    reload_database,
    test_database_connection,
)
from .settings_store import get_database_url, set_database_url
import tempfile
import os
import re

COLORS = {
    "bg": "#eef2f7",
    "header": "#1e3a5f",
    "accent": "#2563eb",
    "accent_hover": "#1d4ed8",
    "card": "#ffffff",
    "muted": "#64748b",
    "border": "#cbd5e1",
    "canvas_bg": "#f8fafc",
}


def _extract_leading_id(raw: str) -> str:
    txt = (raw or "").strip()
    m = re.match(r"^(\d+)", txt)
    return m.group(1) if m else txt


def _warn_if_pdf_needs_pymupdf(template_path: str) -> None:
    if not str(template_path).lower().endswith(".pdf"):
        return
    if pymupdf_available():
        return
    exe = sys.executable
    messagebox.showwarning(
        "Нужен PyMuPDF",
        "Выбран PDF-шаблон. Подстановка меток вида {BuyerName} в тексте страницы "
        "выполняется через пакет PyMuPDF (модуль «fitz»).\n\n"
        f"Сейчас запущено из:\n{exe}\n\n"
        f'Установите:\n  "{exe}" -m pip install pymupdf\n\n'
        "В PyCharm укажите интерпретатор .venv проекта или установите pymupdf для текущего.",
    )


def _suggestions_for_scope(scope: str) -> list[str]:
    if scope == APPLIES_USER:
        return [
            f"{uid} | {name} | {phone or ''}" for uid, name, phone in get_all_users()
        ]
    if scope == APPLIES_REAL_ESTATE:
        return [
            f"{rid} | {addr} | {price or ''}"
            for rid, addr, price in get_all_apartments()
        ]
    if scope == APPLIES_VEHICLE:
        return [
            f"{vid} | {brand} | {price or ''}"
            for vid, brand, price in get_all_vehicles()
        ]
    if scope.startswith("custom:"):
        table_name = scope.split(":", 1)[1]
        rows = [r for r in list_custom_tables() if r[2] == table_name]
        if not rows:
            return []
        _tid, _title, _tn, fields = rows[0]
        data_rows = list_custom_rows(table_name, fields)
        out: list[str] = []
        for row in data_rows:
            rid = row[0]
            a = row[1] if len(row) > 1 else ""
            b = row[2] if len(row) > 2 else ""
            out.append(f"{rid} | {a or ''} | {b or ''}")
        return out
    return []


def _create_id_combobox(parent, scope: str, width: int = 18):
    values = _suggestions_for_scope(scope)
    cb = ttk.Combobox(parent, state="normal", values=values, width=width)

    def _filter(_event=None):
        needle = (cb.get() or "").strip().lower()
        if not needle:
            cb.configure(values=values)
            return
        filtered = [v for v in values if needle in v.lower()]
        cb.configure(values=filtered if filtered else values)

    cb.bind("<KeyRelease>", _filter)
    cb.bind("<Button-1>", _filter)
    return cb


class MainApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Авто_Бухгалтер")
        self.minsize(1024, 720)
        self.geometry("1280x820")
        self.configure(bg=COLORS["bg"])
        self._configure_styles()
        self._build_ui()
        self._apply_initial_window_size()

    def _apply_initial_window_size(self):
        try:
            if sys.platform == "win32":
                self.state("zoomed")
                return
        except tk.TclError:
            pass
        self.update_idletasks()
        sw = max(self.winfo_screenwidth(), 1024)
        sh = max(self.winfo_screenheight(), 720)
        w = min(1600, int(sw * 0.92))
        h = min(1000, int(sh * 0.88))
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2 - 40)
        self.geometry(f"{w}x{h}+{x}+{y}")

    def _configure_styles(self):
        self.style = ttk.Style()
        self.style.theme_use("clam")

        self.style.configure(".", background=COLORS["bg"], foreground="#0f172a")
        self.style.configure("TFrame", background=COLORS["bg"])
        self.style.configure("Card.TFrame", background=COLORS["card"])
        self.style.configure("TNotebook", background=COLORS["bg"], borderwidth=0)
        self.style.configure("TNotebook.Tab", padding=(16, 8), font=("Segoe UI", 11))
        self.style.map("TNotebook.Tab", background=[("selected", COLORS["card"])])
        self.style.configure(
            "Title.TLabel",
            font=("Segoe UI Semibold", 22),
            foreground=COLORS["header"],
            background=COLORS["bg"],
        )
        self.style.configure(
            "Subtitle.TLabel",
            font=("Segoe UI", 11),
            foreground=COLORS["muted"],
            background=COLORS["bg"],
        )
        self.style.configure(
            "Hint.TLabel",
            font=("Segoe UI", 9),
            foreground=COLORS["muted"],
            background=COLORS["card"],
        )
        self.style.configure("TButton", font=("Segoe UI", 10), padding=(14, 8))
        self.style.configure(
            "Accent.TButton",
            font=("Segoe UI Semibold", 10),
            padding=(14, 10),
            background=COLORS["accent"],
            foreground="#ffffff",
            borderwidth=0,
            focuscolor="none",
        )
        self.style.map(
            "Accent.TButton",
            background=[
                ("active", COLORS["accent_hover"]),
                ("pressed", COLORS["accent_hover"]),
                ("!disabled", COLORS["accent"]),
            ],
            foreground=[("!disabled", "#ffffff")],
        )
        self.style.configure("TLabel", font=("Segoe UI", 10), background=COLORS["bg"])
        self.style.configure(
            "Card.TLabel", font=("Segoe UI", 10), background=COLORS["card"]
        )
        self.style.configure("Treeview", font=("Segoe UI", 10), rowheight=26)
        self.style.configure("Treeview.Heading", font=("Segoe UI Semibold", 10))
        self.style.configure(
            "TLabelframe", background=COLORS["card"], bordercolor=COLORS["border"]
        )
        self.style.configure(
            "TLabelframe.Label",
            font=("Segoe UI Semibold", 11),
            foreground=COLORS["header"],
            background=COLORS["card"],
        )

    def _section(self, parent, title, hint, actions):
        lf = ttk.LabelFrame(
            parent, text=f"  {title}  ", padding=(18, 14), style="TLabelframe"
        )
        lf.pack(fill=tk.X, padx=8, pady=10)
        inner = ttk.Frame(lf, style="Card.TFrame")
        inner.pack(fill=tk.X)
        ttk.Label(inner, text=hint, style="Hint.TLabel").pack(anchor=tk.W, pady=(0, 12))
        row = ttk.Frame(inner, style="Card.TFrame")
        row.pack(fill=tk.X)
        for text, cmd, primary in actions:
            style = "Accent.TButton" if primary else "TButton"
            ttk.Button(row, text=text, command=cmd, style=style, width=42).pack(
                fill=tk.X, pady=4
            )

    def _build_ui(self):
        root = ttk.Frame(self, padding=(28, 20))
        root.pack(fill=tk.BOTH, expand=True)

        header = ttk.Frame(root)
        header.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(header, text="Авто_Бухгалтер", style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(
            header,
            text="Документы по сделкам с недвижимостью и авто, учёт контрагентов и объектов в одном окне.",
            style="Subtitle.TLabel",
        ).pack(anchor=tk.W, pady=(4, 0))

        nb = ttk.Notebook(root)
        nb.pack(fill=tk.BOTH, expand=True, pady=(16, 0))

        tab_docs = ttk.Frame(nb, padding=12)
        tab_data = ttk.Frame(nb, padding=12)
        tab_view = ttk.Frame(nb, padding=12)
        nb.add(tab_docs, text="  Документы  ")
        nb.add(tab_data, text="  Ввод данных  ")
        nb.add(tab_view, text="  Просмотр  ")

        lf_docs = ttk.LabelFrame(
            tab_docs,
            text="  Генерация документов  ",
            padding=(18, 14),
            style="TLabelframe",
        )
        lf_docs.pack(fill=tk.X, padx=8, pady=10)
        docs_inner = ttk.Frame(lf_docs, style="Card.TFrame")
        docs_inner.pack(fill=tk.X)
        ttk.Label(
            docs_inner,
            text="Укажите ID из базы и, при необходимости, выберите .docx шаблон вручную. Для доп. значений используйте метки {Ext_*}.",
            style="Hint.TLabel",
        ).pack(anchor=tk.W, pady=(0, 12))
        ttk.Button(
            docs_inner,
            text="Договор купли-продажи недвижимости",
            command=lambda: DocumentWindow(self, "apartment"),
            style="Accent.TButton",
            width=42,
        ).pack(fill=tk.X, pady=4)
        ttk.Button(
            docs_inner,
            text="Договор купли-продажи автомобиля",
            command=lambda: DocumentWindow(self, "vehicle"),
            width=42,
        ).pack(fill=tk.X, pady=4)
        ttk.Button(
            docs_inner,
            text="Заполнить произвольный шаблон по выбранным таблицам",
            command=lambda: FlexibleTemplateWindow(self),
            width=42,
        ).pack(fill=tk.X, pady=4)
        self._saved_templates_buttons_holder = ttk.Frame(
            docs_inner, style="Card.TFrame"
        )
        self._saved_templates_buttons_holder.pack(fill=tk.X, pady=(4, 0))
        self._reload_saved_template_buttons()

        lf_data = ttk.LabelFrame(
            tab_data,
            text="  Добавление записей  ",
            padding=(18, 14),
            style="TLabelframe",
        )
        lf_data.pack(fill=tk.BOTH, expand=True, padx=8, pady=10)
        inner_data = ttk.Frame(lf_data, style="Card.TFrame")
        inner_data.pack(fill=tk.BOTH, expand=True)
        ttk.Label(
            inner_data,
            text="Заполните поля формы — данные попадут в базу для последующей подстановки в документы.",
            style="Hint.TLabel",
        ).pack(anchor=tk.W, pady=(0, 12))

        search_row = ttk.Frame(inner_data, style="Card.TFrame")
        search_row.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(search_row, text="Поиск:", style="Card.TLabel").pack(
            side=tk.LEFT, padx=(0, 8)
        )
        self._add_entry_search = ttk.Entry(search_row)
        self._add_entry_search.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self._add_entry_search.bind(
            "<KeyRelease>", lambda _e: self._apply_add_entry_filter()
        )

        list_wrap = ttk.Frame(inner_data, style="Card.TFrame")
        list_wrap.pack(fill=tk.BOTH, expand=True)
        list_wrap.grid_columnconfigure(0, weight=1)
        list_wrap.grid_rowconfigure(0, weight=1)
        vsb = ttk.Scrollbar(list_wrap, orient=tk.VERTICAL)
        self._add_entry_tree = ttk.Treeview(
            list_wrap,
            columns=("title",),
            show="headings",
            selectmode=tk.BROWSE,
            height=18,
            yscrollcommand=vsb.set,
        )
        self._add_entry_tree.heading("title", text="Действие")
        self._add_entry_tree.column("title", anchor=tk.W, stretch=tk.YES, width=560)
        vsb.config(command=self._add_entry_tree.yview)
        self._add_entry_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        self._add_entry_tree.tag_configure(
            "primary", background=COLORS["accent"], foreground="#ffffff"
        )
        self._add_entry_tree.bind("<Double-1>", self._on_add_entry_activate)
        self._add_entry_tree.bind("<Return>", self._on_add_entry_activate)

        self._add_entry_all_items: list[tuple[str, object]] = []
        self._add_entry_filtered_callbacks: list[object] = []
        self._reload_add_entry_sources()
        lf_templates = ttk.LabelFrame(
            tab_data,
            text="  Работа с шаблонами  ",
            padding=(18, 14),
            style="TLabelframe",
        )
        lf_templates.pack(fill=tk.X, padx=8, pady=(0, 10))
        tpl_actions = ttk.Frame(lf_templates, style="Card.TFrame")
        tpl_actions.pack(fill=tk.X)
        ttk.Button(
            tpl_actions,
            text="Добавить шаблон-кнопку…",
            command=self._add_saved_template,
        ).pack(side=tk.LEFT)
        ttk.Button(
            tpl_actions,
            text="Управление шаблонами…",
            command=self._manage_saved_templates,
        ).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(
            tpl_actions,
            text="Библиотека файлов шаблонов…",
            command=self._manage_template_library,
        ).pack(side=tk.LEFT, padx=(8, 0))

        lf_tables = ttk.LabelFrame(
            tab_data,
            text="  Работа с таблицами  ",
            padding=(18, 14),
            style="TLabelframe",
        )
        lf_tables.pack(fill=tk.X, padx=8, pady=(0, 10))
        tables_actions = ttk.Frame(lf_tables, style="Card.TFrame")
        tables_actions.pack(fill=tk.X)
        ttk.Button(
            tables_actions,
            text="Добавить новую таблицу…",
            command=self._create_custom_table_from_main,
        ).pack(side=tk.LEFT)
        ttk.Button(
            tables_actions,
            text="Управление таблицами…",
            command=self._open_custom_tables_manager,
        ).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(
            tables_actions,
            text="Управление полями…",
            command=lambda: TemplateFieldManagerWindow(
                self, default_applies_to=APPLIES_USER
            ),
        ).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(
            tables_actions,
            text="Подключение к БД…",
            command=self._open_database_settings,
        ).pack(side=tk.LEFT, padx=(8, 0))

        lf_view = ttk.LabelFrame(
            tab_view, text="  Таблицы  ", padding=(18, 14), style="TLabelframe"
        )
        lf_view.pack(fill=tk.X, padx=8, pady=10)
        inner_view = ttk.Frame(lf_view, style="Card.TFrame")
        inner_view.pack(fill=tk.X)
        ttk.Label(
            inner_view,
            text="Быстрый просмотр сохранённых пользователей, объектов и транспорта. Здесь же можно редактировать значения доп. полей.",
            style="Hint.TLabel",
        ).pack(anchor=tk.W, pady=(0, 12))
        ttk.Button(
            inner_view,
            text="Открыть список пользователей",
            command=lambda: DataViewWindow(self, "users"),
            style="Accent.TButton",
            width=42,
        ).pack(fill=tk.X, pady=4)
        ttk.Button(
            inner_view,
            text="Открыть список недвижимости",
            command=lambda: DataViewWindow(self, "apartments"),
            width=42,
        ).pack(fill=tk.X, pady=4)
        ttk.Button(
            inner_view,
            text="Открыть список автомобилей",
            command=lambda: DataViewWindow(self, "vehicles"),
            width=42,
        ).pack(fill=tk.X, pady=4)
        self._custom_tables_buttons_holder = ttk.Frame(inner_view, style="Card.TFrame")
        self._custom_tables_buttons_holder.pack(fill=tk.X)
        self._reload_custom_table_buttons()

        footer = ttk.Frame(root)
        footer.pack(fill=tk.X, pady=(14, 0))
        ttk.Label(
            footer,
            text="Подсказка: сначала внесите данные во вкладке «Ввод данных», затем сформируйте документ во вкладке «Документы».",
            style="Subtitle.TLabel",
        ).pack(anchor=tk.W)

    def _reload_custom_table_buttons(self):
        if not hasattr(self, "_custom_tables_buttons_holder"):
            return
        for w in self._custom_tables_buttons_holder.winfo_children():
            w.destroy()

        rows = list_custom_tables()
        if not rows:
            ttk.Label(
                self._custom_tables_buttons_holder,
                text="Пока нет новых таблиц.",
                style="Hint.TLabel",
            ).pack(anchor=tk.W)
            return

        for _tid, title, table_name, fields in rows:
            ttk.Button(
                self._custom_tables_buttons_holder,
                text=f"Открыть список {title}",
                command=lambda t=title, tn=table_name, f=fields: CustomTableDataWindow(
                    self, t, tn, f
                ),
            ).pack(fill=tk.X, pady=4)

    def _reload_custom_table_add_buttons(self):
        self._reload_add_entry_sources()

    def _reload_add_entry_sources(self):
        if not hasattr(self, "_add_entry_tree"):
            return
        self._add_entry_all_items = [
            (
                "Добавить пользователя (ФИО, паспорт, контакты…)",
                lambda: DataEntryWindow(self, "user"),
            ),
            (
                "Добавить объект недвижимости",
                lambda: DataEntryWindow(self, "apartment"),
            ),
            ("Добавить автомобиль", lambda: DataEntryWindow(self, "vehicle")),
        ]
        for _tid, title, table_name, fields in list_custom_tables():
            self._add_entry_all_items.append(
                (
                    f"Добавить запись в {title}",
                    lambda tn=table_name, f=fields: self._open_add_row_window(tn, f),
                )
            )
        self._apply_add_entry_filter()

    def _apply_add_entry_filter(self):
        if not hasattr(self, "_add_entry_tree"):
            return
        needle = (self._add_entry_search.get() or "").strip().lower()
        for iid in self._add_entry_tree.get_children():
            self._add_entry_tree.delete(iid)
        self._add_entry_filtered_callbacks = []
        for label, cb in self._add_entry_all_items:
            if needle and needle not in label.lower():
                continue
            tags = ("primary",) if label.startswith("Добавить пользователя") else ()
            self._add_entry_tree.insert("", tk.END, values=(label,), tags=tags)
            self._add_entry_filtered_callbacks.append(cb)

    def _on_add_entry_activate(self, event=None):
        sel = self._add_entry_tree.selection()
        if not sel:
            return "break"
        idx = self._add_entry_tree.index(sel[0])
        if 0 <= idx < len(self._add_entry_filtered_callbacks):
            self._add_entry_filtered_callbacks[idx]()
        return "break"

    def _open_add_row_window(self, table_name: str, fields: list[dict]):
        wnd = CustomRowEditorWindow(self, table_name, fields)
        self.wait_window(wnd)

    def _create_custom_table_from_main(self):
        wnd = NewCustomTableWindow(self)
        self.wait_window(wnd)
        self._reload_custom_table_buttons()
        self._reload_custom_table_add_buttons()

    def _open_custom_tables_manager(self):
        wnd = CustomTablesManagerWindow(self)
        self.wait_window(wnd)
        self._reload_custom_table_buttons()
        self._reload_custom_table_add_buttons()

    def _reload_saved_template_buttons(self):
        if not hasattr(self, "_saved_templates_buttons_holder"):
            return
        for w in self._saved_templates_buttons_holder.winfo_children():
            w.destroy()
        rows = list_contract_types()
        if not rows:
            ttk.Label(
                self._saved_templates_buttons_holder,
                text="Пока нет добавленных шаблонов-кнопок.",
                style="Hint.TLabel",
            ).pack(anchor=tk.W)
            return
        for (
            _cid,
            title,
            template_filename,
            _applies_to,
            _custom_table_name,
            sources,
        ) in rows:
            ttk.Button(
                self._saved_templates_buttons_holder,
                text=f"Сформировать: {title}",
                command=lambda t=title, p=template_filename, s=sources: PresetTemplateWindow(
                    self, t, p, s
                ),
            ).pack(fill=tk.X, pady=3)

    def _add_saved_template(self):
        wnd = AddSavedTemplateWindow(self)
        self.wait_window(wnd)
        self._reload_saved_template_buttons()

    def _manage_saved_templates(self):
        wnd = SavedTemplatesManagerWindow(self)
        self.wait_window(wnd)
        self._reload_saved_template_buttons()

    def _manage_template_library(self):
        wnd = TemplateLibraryWindow(self)
        self.wait_window(wnd)

    def _open_database_settings(self):
        wnd = DatabaseConnectionWindow(self)
        self.wait_window(wnd)


class DatabaseConnectionWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Подключение к базе данных")
        self.geometry("760x560")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self._mode = tk.StringVar(value="embedded")
        self._path_var = tk.StringVar()
        self._url_var = tk.StringVar()
        self._pg_host = tk.StringVar()
        self._pg_port = tk.StringVar(value="5432")
        self._pg_user = tk.StringVar()
        self._pg_password = tk.StringVar()
        self._pg_db = tk.StringVar()
        self._load_current()
        self._build()

    def _load_current(self):
        u = get_database_url()
        emb = embedded_sqlite_url().replace("\\", "/")
        if not u:
            self._mode.set("embedded")
            return
        u_norm = u.strip().replace("\\", "/")
        if u_norm == emb:
            self._mode.set("embedded")
            return
        low = u.lower()
        if low.startswith("sqlite:") and ":memory:" not in low:
            try:
                from sqlalchemy.engine.url import make_url

                m = make_url(u)
                if m.database and not str(m.database).startswith(":"):
                    self._mode.set("sqlite_file")
                    self._path_var.set(str(Path(m.database).resolve()))
                    return
            except Exception:
                pass
        if low.startswith("postgresql"):
            try:
                from sqlalchemy.engine.url import make_url

                m = make_url(u)
                self._mode.set("postgres")
                self._pg_host.set(m.host or "")
                self._pg_port.set(str(m.port or 5432))
                self._pg_user.set(m.username or "")
                self._pg_db.set(m.database or "")
                return
            except Exception:
                pass
        self._mode.set("url")
        self._url_var.set(u.strip())

    def _build(self):
        outer = ttk.Frame(self, padding=16)
        outer.pack(fill=tk.BOTH, expand=True)
        ttk.Label(outer, text="Источник данных", style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(
            outer,
            text="По умолчанию — локальный SQLite. Доступны отдельный файл SQLite, PostgreSQL (драйвер psycopg в requirements) "
            "или произвольная строка SQLAlchemy.",
            style="Subtitle.TLabel",
            wraplength=700,
            justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(4, 12))

        modes = ttk.Frame(outer, style="Card.TFrame")
        modes.pack(fill=tk.X)
        ttk.Radiobutton(
            modes,
            text="Встроенная SQLite (data/app.db)",
            variable=self._mode,
            value="embedded",
        ).pack(anchor=tk.W)
        row2 = ttk.Frame(modes, style="Card.TFrame")
        row2.pack(fill=tk.X, pady=(8, 0))
        ttk.Radiobutton(
            row2, text="Другой файл SQLite", variable=self._mode, value="sqlite_file"
        ).pack(side=tk.LEFT)
        ttk.Entry(row2, textvariable=self._path_var, width=50).pack(
            side=tk.LEFT, padx=(8, 4), fill=tk.X, expand=True
        )
        ttk.Button(row2, text="Обзор…", command=self._browse_sqlite).pack(side=tk.LEFT)
        ttk.Radiobutton(
            modes, text="PostgreSQL", variable=self._mode, value="postgres"
        ).pack(anchor=tk.W, pady=(10, 0))

        pg = ttk.LabelFrame(
            modes, text="  Параметры PostgreSQL  ", padding=(10, 8), style="TLabelframe"
        )
        pg.pack(fill=tk.X, pady=(6, 0), padx=(0, 0))
        g = ttk.Frame(pg, style="Card.TFrame")
        g.pack(fill=tk.X)
        ttk.Label(g, text="Хост:", style="Card.TLabel").grid(
            row=0, column=0, sticky="e", padx=(0, 6), pady=3
        )
        ttk.Entry(g, textvariable=self._pg_host, width=36).grid(
            row=0, column=1, sticky="ew", pady=3
        )
        ttk.Label(g, text="Порт:", style="Card.TLabel").grid(
            row=0, column=2, sticky="e", padx=(12, 6), pady=3
        )
        ttk.Entry(g, textvariable=self._pg_port, width=8).grid(
            row=0, column=3, sticky="w", pady=3
        )
        ttk.Label(g, text="Пользователь:", style="Card.TLabel").grid(
            row=1, column=0, sticky="e", padx=(0, 6), pady=3
        )
        ttk.Entry(g, textvariable=self._pg_user, width=36).grid(
            row=1, column=1, sticky="ew", pady=3
        )
        ttk.Label(g, text="Пароль:", style="Card.TLabel").grid(
            row=1, column=2, sticky="e", padx=(12, 6), pady=3
        )
        ttk.Entry(g, textvariable=self._pg_password, width=20, show="*").grid(
            row=1, column=3, sticky="w", pady=3
        )
        ttk.Label(g, text="Имя БД:", style="Card.TLabel").grid(
            row=2, column=0, sticky="e", padx=(0, 6), pady=3
        )
        ttk.Entry(g, textvariable=self._pg_db, width=36).grid(
            row=2, column=1, columnspan=3, sticky="ew", pady=3
        )
        g.columnconfigure(1, weight=1)

        ttk.Radiobutton(
            modes,
            text="Строка подключения SQLAlchemy (вручную)",
            variable=self._mode,
            value="url",
        ).pack(anchor=tk.W, pady=(12, 0))
        ttk.Entry(modes, textvariable=self._url_var, width=86).pack(
            fill=tk.X, pady=(6, 0)
        )

        bar = ttk.Frame(outer)
        bar.pack(fill=tk.X, pady=(18, 0))
        ttk.Button(bar, text="Проверить подключение", command=self._test).pack(
            side=tk.LEFT
        )
        ttk.Button(
            bar,
            text="Сохранить и переподключить",
            command=self._save,
            style="Accent.TButton",
        ).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(
            bar, text="Создать/обновить таблицы", command=self._init_schema
        ).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(bar, text="Закрыть", command=self.destroy).pack(side=tk.RIGHT)

    def _browse_sqlite(self):
        p = filedialog.askopenfilename(
            title="Файл базы SQLite",
            filetypes=[("SQLite", "*.db"), ("Все файлы", "*.*")],
        )
        if p:
            self._path_var.set(p)
            self._mode.set("sqlite_file")

    def _compose_url(self) -> str:
        mode = self._mode.get()
        if mode == "embedded":
            return embedded_sqlite_url()
        if mode == "sqlite_file":
            fp = (self._path_var.get() or "").strip()
            if not fp:
                raise ValueError("Укажите путь к файлу SQLite.")
            p = Path(fp).expanduser().resolve()
            return f"sqlite:///{p.as_posix()}"
        if mode == "postgres":
            return self._build_postgresql_url()
        raw = (self._url_var.get() or "").strip()
        if not raw:
            raise ValueError("Введите строку подключения.")
        return raw

    def _build_postgresql_url(self) -> str:
        host = (self._pg_host.get() or "").strip()
        port = (self._pg_port.get() or "").strip() or "5432"
        user = (self._pg_user.get() or "").strip()
        password = self._pg_password.get() or ""
        dbname = (self._pg_db.get() or "").strip()
        if not host:
            raise ValueError("Укажите хост PostgreSQL.")
        if not user:
            raise ValueError("Укажите пользователя PostgreSQL.")
        if not dbname:
            raise ValueError("Укажите имя базы данных.")
        u = quote_plus(user)
        if password:
            auth = f"{u}:{quote_plus(password)}@"
        else:
            auth = f"{u}@"
        return f"postgresql+psycopg://{auth}{host}:{port}/{dbname}"

    def _test(self):
        try:
            url = self._compose_url()
        except ValueError as e:
            messagebox.showerror("Проверка", str(e))
            return
        ok, msg = test_database_connection(url)
        if ok:
            messagebox.showinfo("Проверка", msg)
        else:
            messagebox.showerror("Проверка", msg)

    def _save(self):
        try:
            url = self._compose_url()
        except ValueError as e:
            messagebox.showerror("Сохранение", str(e))
            return
        if self._mode.get() == "embedded":
            set_database_url(None)
        else:
            set_database_url(url)
        try:
            reload_database()
            if isinstance(self.master, MainApp):
                self.master._reload_custom_table_buttons()
                self.master._reload_custom_table_add_buttons()
                self.master._reload_saved_template_buttons()
            messagebox.showinfo(
                "Готово", "Настройки сохранены, выполнено переподключение к БД."
            )
            self.destroy()
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _init_schema(self):
        if not messagebox.askyesno(
            "Создание таблиц",
            "Выполнить создание/обновление таблиц в текущей базе (init_db)?\n"
            "На пустой базе будут добавлены демо-данные.",
        ):
            return
        try:
            init_db()
            messagebox.showinfo("Готово", "Таблицы созданы или обновлены.")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))


class DocumentWindow(tk.Toplevel):
    _DOC_TITLES = {"apartment": "Недвижимость", "vehicle": "Автомобиль"}

    def __init__(self, parent, doc_type):
        super().__init__(parent)
        self.doc_type = doc_type
        title = self._DOC_TITLES.get(doc_type, doc_type)
        self.title(f"Документ — {title}")
        self.geometry("580x580")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self.file_format = tk.StringVar(value="docx")
        self._custom_template = False
        self.template_path: str | None = None
        self._template_var = tk.StringVar(value="")
        self._create_widgets()
        self._refresh_template_display()

    def _create_widgets(self):
        outer = ttk.Frame(self, padding=24)
        outer.pack(fill=tk.BOTH, expand=True)

        ttk.Label(outer, text="Параметры генерации", style="Title.TLabel").pack(
            anchor=tk.W
        )
        ttk.Label(
            outer,
            text="Введите числовые ID из базы. Шаблон подбирается по типу документа (см. блок ниже).",
            style="Subtitle.TLabel",
        ).pack(anchor=tk.W, pady=(4, 16))

        form = ttk.LabelFrame(outer, text="  Идентификаторы  ", padding=(16, 12))
        form.pack(fill=tk.X, pady=(0, 12))

        self.entries = {}
        fields = self._get_required_fields()
        for idx, field in enumerate(fields):
            ttk.Label(form, text=field, style="Card.TLabel").grid(
                row=idx, column=0, sticky="e", padx=(0, 12), pady=6
            )
            if field in ("ID покупателя", "ID продавца"):
                entry = _create_id_combobox(form, APPLIES_USER, width=36)
            elif field == "ID недвижимости":
                entry = _create_id_combobox(form, APPLIES_REAL_ESTATE, width=36)
            elif field == "ID автомобиля":
                entry = _create_id_combobox(form, APPLIES_VEHICLE, width=36)
            else:
                entry = ttk.Entry(form, width=36)
            entry.grid(row=idx, column=1, sticky="ew", pady=6)
            self.entries[field] = entry
        form.columnconfigure(1, weight=1)

        tpl = ttk.LabelFrame(outer, text="  Шаблон Word  ", padding=(16, 10))
        tpl.pack(fill=tk.X, pady=(0, 12))
        ttk.Label(
            tpl,
            textvariable=self._template_var,
            style="Hint.TLabel",
            wraplength=500,
            justify=tk.LEFT,
        ).pack(anchor=tk.W)
        tpl_btns = ttk.Frame(tpl, style="Card.TFrame")
        tpl_btns.pack(fill=tk.X, pady=(10, 0))
        ttk.Button(tpl_btns, text="Другой шаблон…", command=self._select_template).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Button(
            tpl_btns,
            text="Снова файл из папки template",
            command=self._reset_to_default_template,
        ).pack(side=tk.LEFT)

        fmt = ttk.LabelFrame(outer, text="  Формат файла  ", padding=(16, 10))
        fmt.pack(fill=tk.X, pady=(0, 12))
        rf = ttk.Frame(fmt, style="Card.TFrame")
        rf.pack(fill=tk.X)
        ttk.Radiobutton(
            rf, text="DOCX (Word)", variable=self.file_format, value="docx"
        ).pack(side=tk.LEFT, padx=(0, 20))
        ttk.Radiobutton(rf, text="PDF", variable=self.file_format, value="pdf").pack(
            side=tk.LEFT
        )

        btns = ttk.Frame(outer)
        btns.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(
            btns,
            text="Сгенерировать и сохранить…",
            command=self._generate,
            style="Accent.TButton",
        ).pack(side=tk.LEFT)

    def _get_required_fields(self):
        if self.doc_type == "apartment":
            return ["ID покупателя", "ID продавца", "ID недвижимости"]
        return ["ID покупателя", "ID продавца", "ID автомобиля"]

    def _refresh_template_display(self):
        if (
            self._custom_template
            and self.template_path
            and os.path.isfile(self.template_path)
        ):
            self._template_var.set(
                f"Используется выбранный вами файл:\n{self.template_path}"
            )
            return
        p = default_template_path(self.doc_type)
        if p is not None:
            self.template_path = str(p.resolve())
            self._custom_template = False
            self._template_var.set(f"Подобран автоматически:\n{self.template_path}")
        else:
            self.template_path = None
            self._custom_template = False
            need = expected_template_path(self.doc_type)
            self._template_var.set(
                "Стандартный шаблон не найден.\n"
                f"Создайте или скопируйте файл:\n{need}\n\n"
                "Либо добавьте файл в папку template (список — на вкладке template) или нажмите «Другой шаблон…»."
            )

    def _reset_to_default_template(self):
        self._custom_template = False
        self._refresh_template_display()

    def _select_template(self):
        path = filedialog.askopenfilename(
            filetypes=[
                ("Шаблон документа", "*.docx *.pdf"),
                ("Документ Word", "*.docx"),
                ("PDF", "*.pdf"),
            ],
            title="Выберите файл шаблона",
        )
        if not path:
            return
        self._custom_template = True
        self.template_path = path
        self._template_var.set(f"Используется выбранный вами файл:\n{path}")
        _warn_if_pdf_needs_pymupdf(path)

    def _generate(self):
        temp_docx_path = None
        try:
            if not self.template_path or not os.path.isfile(self.template_path):
                need = expected_template_path(self.doc_type)
                raise ValueError(
                    "Нет файла шаблона. Добавьте документ во вкладке template (папка template) или выберите файл вручную.\n"
                    f"Ожидается: {need}"
                )

            ids = []
            for label, entry in self.entries.items():
                value = _extract_leading_id(entry.get())
                ok, msg = validate_positive_int_str(value, label, required=True)
                if not ok:
                    raise ValueError(msg)
                ids.append(int(value.strip()))
            template_ext = Path(self.template_path).suffix.lower()
            file_ext = self.file_format.get()

            output_path = filedialog.asksaveasfilename(
                defaultextension=f".{file_ext}",
                filetypes=(
                    [("PDF", "*.pdf")] if file_ext == "pdf" else [("Word", "*.docx")]
                ),
                title="Куда сохранить документ",
            )

            if not output_path:
                return

            if template_ext == ".pdf":
                if file_ext != "pdf":
                    raise ValueError(
                        "Для PDF-шаблона доступно сохранение только в формате PDF."
                    )
                if self.doc_type == "apartment":
                    fill_re_apartment_pdf_template(
                        *ids, self.template_path, output_path
                    )
                else:
                    fill_vehicle_pdf_template(*ids, self.template_path, output_path)
                message = f"PDF сохранён:\n{output_path}"
            elif file_ext == "pdf":
                with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
                    temp_docx_path = tmp.name

                if self.doc_type == "apartment":
                    fill_re_apartment_template(*ids, self.template_path, temp_docx_path)
                else:
                    fill_vehicle_template(*ids, self.template_path, temp_docx_path)

                success, msg = convert_docx_to_pdf(temp_docx_path, output_path)
                os.remove(temp_docx_path)
                temp_docx_path = None

                if not success:
                    raise RuntimeError(msg)

                message = f"PDF сохранён:\n{output_path}"

            else:
                if self.doc_type == "apartment":
                    fill_re_apartment_template(*ids, self.template_path, output_path)
                else:
                    fill_vehicle_template(*ids, self.template_path, output_path)

                message = f"Документ Word сохранён:\n{output_path}"

            messagebox.showinfo("Готово", message)
            self.destroy()

        except ValueError as ve:
            messagebox.showerror("Проверьте ввод", str(ve))
        except Exception as e:
            if temp_docx_path and os.path.exists(temp_docx_path):
                try:
                    os.remove(temp_docx_path)
                except OSError:
                    pass
            messagebox.showerror("Ошибка", str(e))


class FlexibleTemplateWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Произвольное заполнение шаблона")
        self.geometry("760x620")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self.template_path: str | None = None
        self.file_format = tk.StringVar(value="docx")
        self._source_options: list[tuple[str, str]] = []
        self._source_labels: dict[str, str] = {}
        self._source_rows: list[dict[str, object]] = []
        self._build()

    def _build(self):
        outer = ttk.Frame(self, padding=20)
        outer.pack(fill=tk.BOTH, expand=True)
        ttk.Label(outer, text="Произвольный шаблон", style="Title.TLabel").pack(
            anchor=tk.W
        )
        ttk.Label(
            outer,
            text="Выберите .docx или .pdf шаблон вручную, затем отметьте таблицы и ID записей, значения которых нужно подставить в метки.",
            style="Subtitle.TLabel",
            wraplength=720,
            justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(4, 10))

        tpl = ttk.LabelFrame(outer, text="  Файл шаблона  ", padding=(12, 10))
        tpl.pack(fill=tk.X, pady=(0, 10))
        self._template_var = tk.StringVar(value="Файл не выбран.")
        ttk.Label(
            tpl,
            textvariable=self._template_var,
            style="Hint.TLabel",
            wraplength=700,
            justify=tk.LEFT,
        ).pack(anchor=tk.W)
        ttk.Button(
            tpl,
            text="Выбрать .docx/.pdf файл…",
            command=self._select_template,
            style="Accent.TButton",
        ).pack(anchor=tk.W, pady=(8, 0))

        src = ttk.LabelFrame(outer, text="  Таблицы и ID  ", padding=(12, 10))
        src.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        ttk.Label(
            src,
            text="Добавьте нужные таблицы и укажите ID записи:",
            style="Hint.TLabel",
        ).pack(anchor=tk.W, pady=(0, 8))
        top_actions = ttk.Frame(src, style="Card.TFrame")
        top_actions.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(
            top_actions,
            text="+ Добавить таблицу",
            command=self._add_source_row,
            style="Accent.TButton",
        ).pack(side=tk.LEFT)
        self._sources_holder = ttk.Frame(src, style="Card.TFrame")
        self._sources_holder.pack(fill=tk.BOTH, expand=True)
        self._build_source_options()
        self._add_source_row()

        fmt = ttk.LabelFrame(outer, text="  Формат файла  ", padding=(12, 10))
        fmt.pack(fill=tk.X, pady=(0, 10))
        rf = ttk.Frame(fmt, style="Card.TFrame")
        rf.pack(fill=tk.X)
        ttk.Radiobutton(
            rf, text="DOCX (Word)", variable=self.file_format, value="docx"
        ).pack(side=tk.LEFT, padx=(0, 20))
        ttk.Radiobutton(rf, text="PDF", variable=self.file_format, value="pdf").pack(
            side=tk.LEFT
        )

        bar = ttk.Frame(outer)
        bar.pack(fill=tk.X)
        ttk.Button(
            bar,
            text="Сгенерировать и сохранить…",
            command=self._generate,
            style="Accent.TButton",
        ).pack(side=tk.RIGHT)

    def _build_source_options(self):
        self._source_options = [
            (APPLIES_USER, "Пользователи"),
            (APPLIES_REAL_ESTATE, "Недвижимость"),
            (APPLIES_VEHICLE, "Автомобили"),
        ]
        for _tid, title, table_name, _fields in list_custom_tables():
            self._source_options.append(
                (f"custom:{table_name}", f"{title} (пользовательская)")
            )
        self._source_labels = {scope: title for scope, title in self._source_options}

    def _source_scope_by_label(self, label: str) -> str | None:
        for scope, scope_label in self._source_options:
            if scope_label == label:
                return scope
        return None

    def _add_source_row(self):
        if not self._source_options:
            self._build_source_options()
        row_frame = ttk.Frame(self._sources_holder, style="Card.TFrame")
        row_frame.grid(row=len(self._source_rows), column=0, sticky="ew", pady=4)
        source_var = tk.StringVar(value=self._source_options[0][1])
        combo = ttk.Combobox(
            row_frame,
            textvariable=source_var,
            state="readonly",
            values=[label for _scope, label in self._source_options],
            width=32,
        )
        combo.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(row_frame, text="ID:", style="Card.TLabel").pack(
            side=tk.LEFT, padx=(0, 6)
        )
        init_scope = self._source_scope_by_label(source_var.get()) or APPLIES_USER
        id_entry = _create_id_combobox(row_frame, init_scope, width=14)
        id_entry.pack(side=tk.LEFT)
        row_data: dict[str, object] = {
            "frame": row_frame,
            "source_var": source_var,
            "id_entry": id_entry,
        }

        def _rebuild_id_entry(_event=None):
            scope = self._source_scope_by_label(source_var.get())
            if not scope:
                return
            old = row_data["id_entry"]
            raw = old.get()
            old.destroy()
            new_id_entry = _create_id_combobox(row_frame, scope, width=14)
            new_id_entry.pack(side=tk.LEFT)
            if raw:
                new_id_entry.set(raw)
            row_data["id_entry"] = new_id_entry
            remove_btn = row_data["remove_btn"]
            remove_btn.pack_forget()
            remove_btn.pack(side=tk.LEFT, padx=(8, 0))

        combo.bind("<<ComboboxSelected>>", _rebuild_id_entry)
        remove_btn = ttk.Button(
            row_frame,
            text="Удалить",
            command=lambda d=row_data: self._remove_source_row(d),
        )
        remove_btn.pack(side=tk.LEFT, padx=(8, 0))
        row_data["remove_btn"] = remove_btn
        self._source_rows.append(row_data)
        self._refresh_source_rows()

    def _remove_source_row(self, row_data: dict[str, object]):
        frame = row_data.get("frame")
        if frame is not None:
            frame.destroy()
        self._source_rows = [r for r in self._source_rows if r is not row_data]
        self._refresh_source_rows()

    def _refresh_source_rows(self):
        for idx, row in enumerate(self._source_rows):
            frame = row["frame"]
            frame.grid(row=idx, column=0, sticky="ew", pady=4)
            remove_btn = row["remove_btn"]
            if len(self._source_rows) <= 1:
                remove_btn.configure(state=tk.DISABLED)
            else:
                remove_btn.configure(state=tk.NORMAL)
        self._sources_holder.columnconfigure(0, weight=1)

    def _select_template(self):
        path = filedialog.askopenfilename(
            filetypes=[
                ("Шаблон документа", "*.docx *.pdf"),
                ("Документ Word", "*.docx"),
                ("PDF", "*.pdf"),
            ],
            title="Выберите файл шаблона",
        )
        if not path:
            return
        self.template_path = path
        self._template_var.set(f"Выбран файл:\n{path}")
        _warn_if_pdf_needs_pymupdf(path)

    def _selected_sources(self) -> list[tuple[str, int]]:
        selected: list[tuple[str, int]] = []
        if not self._source_rows:
            raise ValueError("Добавьте хотя бы одну таблицу и укажите ID.")
        for row in self._source_rows:
            source_var = row["source_var"]
            id_entry = row["id_entry"]
            source_label = source_var.get().strip()
            scope = self._source_scope_by_label(source_label)
            if not scope:
                raise ValueError(
                    f"Некорректная таблица: {source_label or 'не выбрана'}."
                )
            raw_id = _extract_leading_id(id_entry.get().strip())
            if not raw_id:
                raise ValueError(
                    f"Для таблицы '{self._source_labels.get(scope, scope)}' укажите ID."
                )
            if not raw_id.isdigit() or int(raw_id) <= 0:
                raise ValueError(
                    f"ID для таблицы '{self._source_labels.get(scope, scope)}' должен быть положительным целым числом."
                )
            selected.append((scope, int(raw_id)))
        return selected

    def _generate(self):
        temp_docx_path = None
        try:
            if not self.template_path or not os.path.isfile(self.template_path):
                raise ValueError("Сначала выберите .docx или .pdf файл шаблона.")
            source_pairs = self._selected_sources()
            if not source_pairs:
                raise ValueError("Выберите хотя бы одну таблицу и укажите ID.")
            template_ext = Path(self.template_path).suffix.lower()
            file_ext = self.file_format.get()
            output_path = filedialog.asksaveasfilename(
                defaultextension=f".{file_ext}",
                filetypes=(
                    [("PDF", "*.pdf")] if file_ext == "pdf" else [("Word", "*.docx")]
                ),
                title="Куда сохранить документ",
            )
            if not output_path:
                return

            if template_ext == ".pdf":
                if file_ext != "pdf":
                    raise ValueError(
                        "Для PDF-шаблона доступно сохранение только в формате PDF."
                    )
                fill_template_for_sources_pdf(
                    source_pairs, self.template_path, output_path
                )
                message = f"PDF сохранён:\n{output_path}"
            elif file_ext == "pdf":
                with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
                    temp_docx_path = tmp.name
                fill_template_for_sources(
                    source_pairs, self.template_path, temp_docx_path
                )
                success, msg = convert_docx_to_pdf(temp_docx_path, output_path)
                os.remove(temp_docx_path)
                temp_docx_path = None
                if not success:
                    raise RuntimeError(msg)
                message = f"PDF сохранён:\n{output_path}"
            else:
                fill_template_for_sources(source_pairs, self.template_path, output_path)
                message = f"Документ Word сохранён:\n{output_path}"

            messagebox.showinfo("Готово", message)
            self.destroy()
        except ValueError as ve:
            messagebox.showerror("Проверьте ввод", str(ve))
        except Exception as e:
            if temp_docx_path and os.path.exists(temp_docx_path):
                try:
                    os.remove(temp_docx_path)
                except OSError:
                    pass
            messagebox.showerror("Ошибка", str(e))


class TemplateLibraryWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Библиотека шаблонов")
        self.geometry("940x560")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self._build()
        self._reload()

    def _build(self):
        outer = ttk.Frame(self, padding=16)
        outer.pack(fill=tk.BOTH, expand=True)
        ttk.Label(outer, text="Файлы шаблонов .docx", style="Title.TLabel").pack(
            anchor=tk.W
        )
        ttk.Label(
            outer,
            text="Создавайте, импортируйте, переименовывайте и удаляйте шаблоны в локальной библиотеке.",
            style="Subtitle.TLabel",
        ).pack(anchor=tk.W, pady=(4, 10))

        cols = ("name",)
        self._tree = ttk.Treeview(
            outer, columns=cols, show="headings", selectmode=tk.BROWSE
        )
        self._tree.heading("name", text="Имя файла")
        self._tree.column("name", width=860, anchor=tk.W)
        self._tree.pack(fill=tk.BOTH, expand=True)

        bar = ttk.Frame(outer)
        bar.pack(fill=tk.X, pady=(10, 0))
        ttk.Button(bar, text="Создать пустой…", command=self._create_empty).pack(
            side=tk.LEFT
        )
        ttk.Button(bar, text="Импортировать .docx…", command=self._import_docx).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        ttk.Button(bar, text="Переименовать…", command=self._rename_selected).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        ttk.Button(bar, text="Удалить", command=self._delete_selected).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        ttk.Button(bar, text="Обновить", command=self._reload).pack(side=tk.RIGHT)

    def _reload(self):
        for iid in self._tree.get_children():
            self._tree.delete(iid)
        for name in list_templates():
            self._tree.insert("", tk.END, values=(name,))

    def _selected_name(self) -> str:
        sel = self._tree.selection()
        if not sel:
            return ""
        vals = self._tree.item(sel[0], "values")
        return str(vals[0]) if vals else ""

    def _ask_name(self, title: str, prompt: str, initial: str = "") -> str:
        w = tk.Toplevel(self)
        w.title(title)
        w.geometry("500x130")
        w.transient(self)
        w.grab_set()
        ttk.Frame(w, padding=12).pack(fill=tk.BOTH, expand=True)
        root = w.winfo_children()[0]
        ttk.Label(root, text=prompt).pack(anchor=tk.W, pady=(0, 6))
        var = tk.StringVar(value=initial)
        entry = ttk.Entry(root, textvariable=var, width=52)
        entry.pack(fill=tk.X)
        entry.focus_set()
        result = {"value": ""}

        def _ok():
            result["value"] = var.get().strip()
            w.destroy()

        btns = ttk.Frame(root)
        btns.pack(fill=tk.X, pady=(10, 0))
        ttk.Button(btns, text="Отмена", command=w.destroy).pack(side=tk.RIGHT)
        ttk.Button(btns, text="OK", command=_ok, style="Accent.TButton").pack(
            side=tk.RIGHT, padx=(0, 8)
        )
        w.wait_window()
        return str(result["value"])

    def _create_empty(self):
        name = self._ask_name("Новый шаблон", "Введите имя файла (можно без .docx):")
        if not name:
            return
        try:
            create_empty_template(name)
            self._reload()
            messagebox.showinfo("Готово", "Пустой шаблон создан.")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _import_docx(self):
        src = filedialog.askopenfilename(
            filetypes=[("Документ Word", "*.docx")], title="Выберите .docx файл"
        )
        if not src:
            return
        target_name = self._ask_name(
            "Импорт шаблона", "Имя файла в библиотеке (пусто = исходное):"
        )
        try:
            import_template(src, target_name or None)
            self._reload()
            messagebox.showinfo("Готово", "Шаблон импортирован.")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _rename_selected(self):
        old_name = self._selected_name()
        if not old_name:
            messagebox.showwarning("Нет выбора", "Выберите шаблон в списке.")
            return
        new_name = self._ask_name(
            "Переименование", "Новое имя файла:", initial=old_name
        )
        if not new_name:
            return
        try:
            rename_template(old_name, new_name)
            self._reload()
            messagebox.showinfo("Готово", "Шаблон переименован.")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _delete_selected(self):
        name = self._selected_name()
        if not name:
            messagebox.showwarning("Нет выбора", "Выберите шаблон в списке.")
            return
        if not messagebox.askyesno(
            "Удаление", f"Удалить шаблон '{name}' из библиотеки?"
        ):
            return
        try:
            delete_template(name)
            self._reload()
            messagebox.showinfo("Готово", "Шаблон удалён.")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))


class AddSavedTemplateWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Добавить шаблон-кнопку")
        self.geometry("760x680")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self.template_path: str | None = None
        self._template_src = tk.StringVar(value="library")
        self._library_choice = tk.StringVar()
        self._source_options: list[tuple[str, str]] = []
        self._source_rows: list[dict[str, object]] = []
        self._build()

    def _build(self):
        outer = ttk.Frame(self, padding=20)
        outer.pack(fill=tk.BOTH, expand=True)
        ttk.Label(outer, text="Новая кнопка генерации", style="Title.TLabel").pack(
            anchor=tk.W
        )
        ttk.Label(
            outer,
            text="Добавьте шаблон, который появится отдельной кнопкой во вкладке «Документы».",
            style="Subtitle.TLabel",
            wraplength=720,
            justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(4, 10))

        base = ttk.LabelFrame(outer, text="  Параметры  ", padding=(12, 10))
        base.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(base, text="Название кнопки:", style="Card.TLabel").grid(
            row=0, column=0, sticky="e", padx=(0, 8), pady=5
        )
        self._title_entry = ttk.Entry(base, width=48)
        self._title_entry.grid(row=0, column=1, sticky="ew", pady=5)
        ttk.Label(base, text="Шаблон:", style="Card.TLabel").grid(
            row=1, column=0, sticky="ne", padx=(0, 8), pady=5
        )
        tpl_block = ttk.Frame(base, style="Card.TFrame")
        tpl_block.grid(row=1, column=1, rowspan=2, sticky="ew", pady=(4, 6))
        r0 = ttk.Frame(tpl_block, style="Card.TFrame")
        r0.pack(anchor=tk.W)
        ttk.Radiobutton(
            r0,
            text="Из библиотеки",
            variable=self._template_src,
            value="library",
            command=self._sync_template_widgets,
        ).pack(side=tk.LEFT)
        ttk.Radiobutton(
            r0,
            text="Внешний файл",
            variable=self._template_src,
            value="external",
            command=self._sync_template_widgets,
        ).pack(side=tk.LEFT, padx=(16, 0))
        lib_row = ttk.Frame(tpl_block, style="Card.TFrame")
        lib_row.pack(fill=tk.X, pady=(8, 0))
        ttk.Label(lib_row, text="Файл в папке template:", style="Card.TLabel").pack(
            side=tk.LEFT
        )
        lib_names = list_templates()
        self._lib_combo = ttk.Combobox(
            lib_row,
            textvariable=self._library_choice,
            state="readonly",
            values=lib_names,
            width=38,
        )
        self._lib_combo.pack(side=tk.LEFT, padx=(6, 0), fill=tk.X, expand=True)
        if lib_names:
            self._lib_combo.current(0)
        self._lib_combo.bind(
            "<<ComboboxSelected>>", lambda _e: self._sync_template_widgets()
        )
        ext_row = ttk.Frame(tpl_block, style="Card.TFrame")
        ext_row.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(
            ext_row, text="Выбрать .docx на диске…", command=self._select_template
        ).pack(side=tk.LEFT)
        self._template_var = tk.StringVar(value="")
        ttk.Label(
            tpl_block,
            textvariable=self._template_var,
            style="Hint.TLabel",
            justify=tk.LEFT,
            wraplength=520,
        ).pack(anchor=tk.W, pady=(8, 0))
        self._sync_template_widgets()
        base.columnconfigure(1, weight=1)

        src = ttk.LabelFrame(outer, text="  Таблицы для ввода ID  ", padding=(12, 10))
        src.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        ttk.Label(
            src,
            text="Добавляйте таблицы кнопкой '+' (можно повторять одну и ту же):",
            style="Hint.TLabel",
        ).pack(anchor=tk.W, pady=(0, 8))
        top_actions = ttk.Frame(src, style="Card.TFrame")
        top_actions.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(
            top_actions,
            text="+ Добавить таблицу",
            command=self._add_source_row,
            style="Accent.TButton",
        ).pack(side=tk.LEFT)
        self._sources_holder = ttk.Frame(src, style="Card.TFrame")
        self._sources_holder.pack(fill=tk.BOTH, expand=True)
        self._build_sources()

        bar = ttk.Frame(outer)
        bar.pack(fill=tk.X)
        ttk.Button(
            bar, text="Сохранить", command=self._save, style="Accent.TButton"
        ).pack(side=tk.RIGHT)

    def _build_sources(self):
        self._source_options = [
            (APPLIES_USER, "Пользователи"),
            (APPLIES_REAL_ESTATE, "Недвижимость"),
            (APPLIES_VEHICLE, "Автомобили"),
        ]
        for _tid, title, table_name, _fields in list_custom_tables():
            self._source_options.append(
                (f"custom:{table_name}", f"{title} (пользовательская)")
            )
        self._add_source_row()

    def _scope_by_label(self, label: str) -> str | None:
        for scope, scope_label in self._source_options:
            if scope_label == label:
                return scope
        return None

    def _add_source_row(self):
        if not self._source_options:
            return
        row = ttk.Frame(self._sources_holder, style="Card.TFrame")
        row.grid(row=len(self._source_rows), column=0, sticky="ew", pady=4)
        source_var = tk.StringVar(value=self._source_options[0][1])
        combo = ttk.Combobox(
            row,
            textvariable=source_var,
            state="readonly",
            values=[label for _scope, label in self._source_options],
            width=32,
        )
        combo.pack(side=tk.LEFT)
        row_data: dict[str, object] = {"frame": row, "source_var": source_var}
        remove_btn = ttk.Button(
            row, text="Удалить", command=lambda d=row_data: self._remove_source_row(d)
        )
        remove_btn.pack(side=tk.LEFT, padx=(8, 0))
        row_data["remove_btn"] = remove_btn
        self._source_rows.append(row_data)
        self._refresh_source_rows()

    def _remove_source_row(self, row_data: dict[str, object]):
        frame = row_data.get("frame")
        if frame is not None:
            frame.destroy()
        self._source_rows = [r for r in self._source_rows if r is not row_data]
        self._refresh_source_rows()

    def _refresh_source_rows(self):
        for idx, row_data in enumerate(self._source_rows):
            frame = row_data["frame"]
            frame.grid(row=idx, column=0, sticky="ew", pady=4)
            remove_btn = row_data["remove_btn"]
            if len(self._source_rows) <= 1:
                remove_btn.configure(state=tk.DISABLED)
            else:
                remove_btn.configure(state=tk.NORMAL)
        self._sources_holder.columnconfigure(0, weight=1)

    def _sync_template_widgets(self):
        if self._template_src.get() == "library":
            self._lib_combo.configure(state="readonly")
            names = list_templates()
            self._lib_combo.configure(values=names)
            cur = (self._library_choice.get() or "").strip()
            if names:
                if cur not in names:
                    self._lib_combo.current(0)
                else:
                    self._lib_combo.set(cur)
            p = (
                (template_dir() / (self._library_choice.get() or "")).resolve()
                if self._library_choice.get()
                else None
            )
            if p and p.is_file():
                self._template_var.set(f"Будет использован: {p}")
            elif not names:
                self._template_var.set(
                    "В папке template нет .docx — откройте «Библиотека файлов шаблонов…»."
                )
            else:
                self._template_var.set("Выберите файл в списке.")
        else:
            self._lib_combo.configure(state="disabled")
            if self.template_path and os.path.isfile(self.template_path):
                self._template_var.set(f"Внешний файл:\n{self.template_path}")
            else:
                self._template_var.set(
                    "Файл не выбран — нажмите «Выбрать .docx на диске…»."
                )

    def _select_template(self):
        path = filedialog.askopenfilename(
            filetypes=[("Документ Word", "*.docx")],
            title="Выберите файл шаблона",
        )
        if not path:
            return
        self._template_src.set("external")
        self.template_path = path
        self._sync_template_widgets()

    def _save(self):
        title = self._title_entry.get().strip()
        if not title:
            messagebox.showerror("Ошибка", "Введите название кнопки.")
            return
        if self._template_src.get() == "library":
            name = (self._library_choice.get() or "").strip()
            if not name:
                messagebox.showerror(
                    "Ошибка",
                    "Выберите шаблон из библиотеки или добавьте файлы в папку template.",
                )
                return
            lib_path = template_dir() / name
            if not lib_path.is_file():
                messagebox.showerror("Ошибка", "Выбранный файл не найден в библиотеке.")
                return
            stored_template = name
        else:
            if not self.template_path or not os.path.isfile(self.template_path):
                messagebox.showerror(
                    "Ошибка", "Выберите существующий внешний .docx файл шаблона."
                )
                return
            stored_template = str(Path(self.template_path).resolve())
        if not self._source_rows:
            messagebox.showerror("Ошибка", "Добавьте хотя бы одну таблицу.")
            return
        sources: list[str] = []
        for row_data in self._source_rows:
            source_var = row_data["source_var"]
            label = source_var.get().strip()
            scope = self._scope_by_label(label)
            if not scope:
                messagebox.showerror(
                    "Ошибка", f"Некорректная таблица: {label or 'не выбрана'}."
                )
                return
            sources.append(scope)
        if not sources:
            messagebox.showerror("Ошибка", "Добавьте хотя бы одну таблицу.")
            return
        ok, msg = add_contract_type(
            title, stored_template, APPLIES_USER, unknown_tags=sources
        )
        if ok:
            messagebox.showinfo("Готово", "Шаблон-кнопка добавлен.")
            self.destroy()
        else:
            messagebox.showerror("Ошибка", msg)


class SavedTemplatesManagerWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Управление шаблонами-кнопками")
        self.geometry("860x520")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self._build()
        self._reload()

    def _build(self):
        outer = ttk.Frame(self, padding=16)
        outer.pack(fill=tk.BOTH, expand=True)
        cols = ("id", "title", "template")
        self._tree = ttk.Treeview(
            outer, columns=cols, show="headings", selectmode=tk.BROWSE
        )
        self._tree.heading("id", text="ID")
        self._tree.column("id", width=70, anchor=tk.CENTER)
        self._tree.heading("title", text="Кнопка")
        self._tree.column("title", width=220)
        self._tree.heading("template", text="Файл шаблона")
        self._tree.column("template", width=520)
        self._tree.pack(fill=tk.BOTH, expand=True)
        bar = ttk.Frame(outer)
        bar.pack(fill=tk.X, pady=(10, 0))
        ttk.Button(bar, text="Удалить", command=self._delete).pack(side=tk.LEFT)
        ttk.Button(bar, text="Обновить", command=self._reload).pack(side=tk.RIGHT)

    def _reload(self):
        for iid in self._tree.get_children():
            self._tree.delete(iid)
        for (
            cid,
            title,
            template_filename,
            _applies_to,
            _custom_table_name,
            _sources,
        ) in list_contract_types():
            self._tree.insert("", tk.END, values=(cid, title, template_filename))

    def _delete(self):
        sel = self._tree.selection()
        if not sel:
            messagebox.showwarning("Нет выбора", "Выберите шаблон в списке.")
            return
        cid = int(self._tree.item(sel[0], "values")[0])
        if not messagebox.askyesno("Удаление", "Удалить выбранный шаблон-кнопку?"):
            return
        ok, msg = delete_contract_type(cid)
        if ok:
            self._reload()
            messagebox.showinfo("Готово", msg)
        else:
            messagebox.showerror("Ошибка", msg)


class PresetTemplateWindow(tk.Toplevel):
    def __init__(
        self, parent, title: str, template_path: str, source_scopes: list[str]
    ):
        super().__init__(parent)
        self.title(f"Генерация: {title}")
        self.geometry("760x560")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self._stored_template = template_path
        self.template_path = (
            resolve_contract_template_path(template_path) or template_path
        )
        self.file_format = tk.StringVar(value="docx")
        self._source_scopes = list(source_scopes or [])
        self._source_rows: list[tuple[str, ttk.Entry]] = []
        self._source_labels = self._source_label_map()
        self._build()

    def _source_label_map(self) -> dict[str, str]:
        labels = {
            APPLIES_USER: "Пользователи",
            APPLIES_REAL_ESTATE: "Недвижимость",
            APPLIES_VEHICLE: "Автомобили",
        }
        for _tid, title, table_name, _fields in list_custom_tables():
            labels[f"custom:{table_name}"] = f"{title} (пользовательская)"
        return labels

    def _build(self):
        outer = ttk.Frame(self, padding=20)
        outer.pack(fill=tk.BOTH, expand=True)
        ttk.Label(
            outer, text="Заполнение по шаблону-кнопке", style="Title.TLabel"
        ).pack(anchor=tk.W)
        ttk.Label(
            outer,
            text=f"Шаблон (в БД: {self._stored_template}):\n{self.template_path}",
            style="Hint.TLabel",
            justify=tk.LEFT,
            wraplength=720,
        ).pack(anchor=tk.W, pady=(4, 10))
        src = ttk.LabelFrame(outer, text="  ID по таблицам  ", padding=(12, 10))
        src.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        if not self._source_scopes:
            ttk.Label(
                src,
                text="Для этого шаблона не задан список таблиц.",
                style="Hint.TLabel",
            ).pack(anchor=tk.W)
        for idx, scope in enumerate(self._source_scopes):
            row = ttk.Frame(src, style="Card.TFrame")
            row.grid(row=idx, column=0, sticky="ew", pady=4)
            ttk.Label(
                row, text=self._source_labels.get(scope, scope), style="Card.TLabel"
            ).pack(side=tk.LEFT)
            ttk.Label(row, text="ID:", style="Card.TLabel").pack(
                side=tk.LEFT, padx=(12, 6)
            )
            ent = _create_id_combobox(row, scope, width=14)
            ent.pack(side=tk.LEFT)
            self._source_rows.append((scope, ent))
        src.columnconfigure(0, weight=1)

        fmt = ttk.LabelFrame(outer, text="  Формат файла  ", padding=(12, 10))
        fmt.pack(fill=tk.X, pady=(0, 10))
        rf = ttk.Frame(fmt, style="Card.TFrame")
        rf.pack(fill=tk.X)
        ttk.Radiobutton(
            rf, text="DOCX (Word)", variable=self.file_format, value="docx"
        ).pack(side=tk.LEFT, padx=(0, 20))
        ttk.Radiobutton(rf, text="PDF", variable=self.file_format, value="pdf").pack(
            side=tk.LEFT
        )
        bar = ttk.Frame(outer)
        bar.pack(fill=tk.X)
        ttk.Button(
            bar,
            text="Сгенерировать и сохранить…",
            command=self._generate,
            style="Accent.TButton",
        ).pack(side=tk.RIGHT)

    def _selected_sources(self) -> list[tuple[str, int]]:
        out: list[tuple[str, int]] = []
        for scope, ent in self._source_rows:
            raw = _extract_leading_id(ent.get().strip())
            if not raw:
                raise ValueError(
                    f"Укажите ID для таблицы '{self._source_labels.get(scope, scope)}'."
                )
            if not raw.isdigit() or int(raw) <= 0:
                raise ValueError(
                    f"ID для таблицы '{self._source_labels.get(scope, scope)}' должен быть положительным целым числом."
                )
            out.append((scope, int(raw)))
        return out

    def _generate(self):
        temp_docx_path = None
        try:
            tpl_path = resolve_contract_template_path(self._stored_template)
            if not tpl_path or not os.path.isfile(tpl_path):
                raise ValueError(
                    "Файл шаблона не найден. Проверьте библиотеку template или путь к внешнему файлу."
                )
            source_pairs = self._selected_sources()
            file_ext = self.file_format.get()
            output_path = filedialog.asksaveasfilename(
                defaultextension=f".{file_ext}",
                filetypes=(
                    [("PDF", "*.pdf")] if file_ext == "pdf" else [("Word", "*.docx")]
                ),
                title="Куда сохранить документ",
            )
            if not output_path:
                return
            if file_ext == "pdf":
                with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
                    temp_docx_path = tmp.name
                fill_template_for_sources(source_pairs, tpl_path, temp_docx_path)
                success, msg = convert_docx_to_pdf(temp_docx_path, output_path)
                os.remove(temp_docx_path)
                temp_docx_path = None
                if not success:
                    raise RuntimeError(msg)
                message = f"PDF сохранён:\n{output_path}"
            else:
                fill_template_for_sources(source_pairs, tpl_path, output_path)
                message = f"Документ Word сохранён:\n{output_path}"
            messagebox.showinfo("Готово", message)
            self.destroy()
        except ValueError as ve:
            messagebox.showerror("Проверьте ввод", str(ve))
        except Exception as e:
            if temp_docx_path and os.path.exists(temp_docx_path):
                try:
                    os.remove(temp_docx_path)
                except OSError:
                    pass
            messagebox.showerror("Ошибка", str(e))


class DataEntryWindow(tk.Toplevel):
    _TYPE_NAMES = {
        "user": "пользователя",
        "apartment": "недвижимости",
        "vehicle": "автомобиля",
    }

    def __init__(self, parent, data_type, edit_id=None):
        super().__init__(parent)
        self.data_type = data_type
        self.edit_id = int(edit_id) if edit_id is not None else None
        name = self._TYPE_NAMES.get(data_type, data_type)
        title_prefix = "Редактирование" if self.edit_id is not None else "Новая запись"
        self.title(f"{title_prefix} — {name}")
        self.geometry("640x620")
        self.minsize(520, 480)
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self._custom_entries: dict[int, ttk.Entry] = {}
        self._create_form()
        if self.edit_id is not None:
            self._prefill_data()

    def _create_form(self):
        outer = ttk.Frame(self, padding=20)
        outer.pack(fill=tk.BOTH, expand=True)

        ttk.Label(outer, text="Заполните поля", style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(
            outer,
            text="Обязательные поля — по смыслу сделки; даты в формате дд.мм.гггг, где указано.",
            style="Subtitle.TLabel",
        ).pack(anchor=tk.W, pady=(2, 10))

        wrap = ttk.Frame(outer)
        wrap.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(wrap, highlightthickness=0, bg=COLORS["canvas_bg"])
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas, style="Card.TFrame", padding=(16, 12))

        inner.bind(
            "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        cw = canvas.create_window((0, 0), window=inner, anchor="nw")

        def _resize_canvas(event):
            canvas.itemconfigure(cw, width=event.width)

        canvas.bind("<Configure>", _resize_canvas)
        canvas.configure(yscrollcommand=vsb.set)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        def _wheel(event):
            if canvas.winfo_containing(event.x_root, event.y_root) == canvas:
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _wheel))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

        fields = self._get_fields_config()
        self.entries = {}
        for idx, (label, field) in enumerate(fields):
            ttk.Label(inner, text=label, style="Card.TLabel").grid(
                row=idx, column=0, padx=(0, 12), pady=5, sticky="ne"
            )
            if field in ("seller_id", "buyer_id"):
                entry = _create_id_combobox(inner, APPLIES_USER, width=48)
            else:
                entry = ttk.Entry(inner, width=48)
            entry.grid(row=idx, column=1, pady=5, sticky="ew")
            self.entries[field] = entry
        if self.edit_id is not None:
            self._build_inline_custom_fields(inner, start_row=len(fields))
        inner.columnconfigure(1, weight=1)

        bar = ttk.Frame(outer)
        bar.pack(fill=tk.X, pady=(14, 0))
        btn_text = (
            "Сохранить изменения" if self.edit_id is not None else "Сохранить в базу"
        )
        ttk.Button(bar, text=btn_text, command=self._save, style="Accent.TButton").pack(
            side=tk.RIGHT
        )

    def _get_fields_config(self):
        if self.data_type == "user":
            return [
                ("ФИО", "name"),
                ("Дата рождения (дд.мм.гггг)", "birth_date"),
                ("Серия паспорта", "passport_series"),
                ("Номер паспорта", "passport_number"),
                ("Дата выдачи паспорта", "passport_issued_date"),
                ("Кем выдан", "passport_issued_by"),
                ("Адрес", "address"),
                ("Телефон", "phone"),
                ("Место рождения", "place_of_birth"),
            ]
        elif self.data_type == "apartment":
            return [
                ("Адрес", "address"),
                ("Общая площадь", "area"),
                ("Жилая площадь", "living_area"),
                ("Количество комнат", "rooms"),
                ("Этаж", "floor"),
                ("Всего этажей", "total_floors"),
                ("Кадастровый номер", "cadastral_number"),
                ("Цена", "price"),
                ("ID продавца", "seller_id"),
                ("ID покупателя", "buyer_id"),
                ("Дата регистрации", "registry_date"),
                ("Дата выписки", "extract_date"),
                ("Номер выписки", "extract_number"),
                ("Документ собственности", "ownership_doc"),
            ]
        return [
            ("Марка и модель", "brand_model"),
            ("Категория", "category"),
            ("Тип ПТС", "type_pts"),
            ("Рег. номер", "reg_number"),
            ("VIN", "vin"),
            ("Год выпуска", "year"),
            ("Двигатель", "engine"),
            ("Шасси", "chassis"),
            ("Кузов", "body"),
            ("Цвет", "color"),
            ("Цена", "price"),
            ("ID продавца", "seller_id"),
            ("ID покупателя", "buyer_id"),
            ("Серия ПТС", "passport_series"),
            ("Номер ПТС", "passport_number"),
            ("Кем выдан ПТС", "passport_issued_by"),
            ("Серия свидетельства", "reg_series"),
            ("Номер свидетельства", "reg_num"),
            ("Кем выдано свидетельство", "reg_issued_by"),
        ]

    def _applies_code(self) -> str:
        return {
            "user": APPLIES_USER,
            "apartment": APPLIES_REAL_ESTATE,
            "vehicle": APPLIES_VEHICLE,
        }[self.data_type]

    def _build_inline_custom_fields(self, parent, start_row: int):
        rows = get_editor_rows(self._applies_code(), self.edit_id)
        if not rows:
            return
        row_idx = start_row
        for fid, title, _placeholder, value in rows:
            ttk.Label(parent, text=title, style="Card.TLabel").grid(
                row=row_idx, column=0, padx=(0, 12), pady=5, sticky="ne"
            )
            ent = ttk.Entry(parent, width=48)
            ent.grid(row=row_idx, column=1, pady=5, sticky="ew")
            ent.insert(0, value)
            self._custom_entries[fid] = ent
            row_idx += 1

    def _save(self):
        try:
            data = {field: entry.get() for field, entry in self.entries.items()}
            for key in ("seller_id", "buyer_id"):
                if key in data:
                    data[key] = _extract_leading_id(data[key])
            is_edit = self.edit_id is not None
            if self.data_type == "user":
                result = (
                    update_user(self.edit_id, **data) if is_edit else add_user(**data)
                )
            elif self.data_type == "apartment":
                result = (
                    update_apartment(self.edit_id, **data)
                    if is_edit
                    else add_apartment(**data)
                )
            else:
                result = (
                    update_vehicle(self.edit_id, **data)
                    if is_edit
                    else add_vehicle(**data)
                )

            if result[0]:
                if is_edit and self._custom_entries:
                    pairs = [
                        (fid, ent.get()) for fid, ent in self._custom_entries.items()
                    ]
                    ok_custom, msg_custom = save_entity_field_values(
                        self.edit_id, pairs
                    )
                    if not ok_custom:
                        messagebox.showerror("Ошибка", msg_custom)
                        return
                messagebox.showinfo("Сохранено", result[1])
                self.destroy()
            else:
                messagebox.showerror("Не удалось сохранить", result[1])
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _prefill_data(self):
        if self.data_type == "user":
            data = get_user_by_id(self.edit_id)
        elif self.data_type == "apartment":
            data = get_apartment_by_id(self.edit_id)
        else:
            data = get_vehicle_by_id(self.edit_id)
        if not data:
            messagebox.showerror("Ошибка", "Запись не найдена для редактирования.")
            self.destroy()
            return
        for field, entry in self.entries.items():
            entry.delete(0, tk.END)
            entry.insert(0, str(data.get(field, "")))


class DataViewWindow(tk.Toplevel):
    _TITLES = {
        "users": "Пользователи",
        "apartments": "Недвижимость",
        "vehicles": "Автомобили",
    }

    def __init__(self, parent, data_type):
        super().__init__(parent)
        self.data_type = data_type
        self.title(self._TITLES.get(data_type, data_type))
        self.geometry("1100x620")
        self.minsize(800, 400)
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self._create_table()

    def _create_table(self):
        outer = ttk.Frame(self, padding=16)
        outer.pack(fill=tk.BOTH, expand=True)

        top = ttk.Frame(outer)
        top.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(top, text="Данные из базы", style="Title.TLabel").pack(side=tk.LEFT)
        applies_map = {
            "users": APPLIES_USER,
            "apartments": APPLIES_REAL_ESTATE,
            "vehicles": APPLIES_VEHICLE,
        }
        current_applies = applies_map[self.data_type]
        ttk.Button(
            top,
            text="Просмотр меток",
            command=lambda a=current_applies: TagsViewerWindow(self, applies_filter=a),
        ).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(top, text="Обновить", command=self._refresh).pack(side=tk.RIGHT)
        ttk.Button(
            top, text="Удалить выбранную строку", command=self._delete_selected
        ).pack(side=tk.RIGHT, padx=(0, 10))
        ttk.Button(
            top, text="Редактировать выбранную строку…", command=self._edit_selected
        ).pack(side=tk.RIGHT, padx=(0, 10))

        table_frame = ttk.Frame(outer)
        table_frame.pack(fill=tk.BOTH, expand=True)
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)

        columns, _ = self._get_table_data()
        self.tree = ttk.Treeview(
            table_frame, columns=columns, show="headings", selectmode=tk.BROWSE
        )
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=140, minwidth=80, anchor=tk.W, stretch=tk.YES)

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        self._load_rows()

    def _get_table_data(self):
        if self.data_type == "users":
            return ("ID", "ФИО", "Телефон"), get_all_users()
        elif self.data_type == "apartments":
            return ("ID", "Адрес", "Цена"), get_all_apartments()
        return ("ID", "Марка", "Цена"), get_all_vehicles()

    def _load_rows(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        _, data = self._get_table_data()
        for item in data:
            self.tree.insert("", tk.END, values=item)

    def _refresh(self):
        self._load_rows()

    def _selected_id(self):
        sel = self.tree.selection()
        if not sel:
            return None
        vals = self.tree.item(sel[0], "values")
        return int(vals[0]) if vals else None

    def _edit_selected(self):
        selected_id = self._selected_id()
        if selected_id is None:
            messagebox.showwarning("Нет выбора", "Выделите строку в таблице.")
            return
        entity_map = {"users": "user", "apartments": "apartment", "vehicles": "vehicle"}
        wnd = DataEntryWindow(self, entity_map[self.data_type], edit_id=selected_id)
        self.wait_window(wnd)
        self._refresh()

    def _delete_selected(self):
        selected_id = self._selected_id()
        if selected_id is None:
            messagebox.showwarning("Нет выбора", "Выделите строку в таблице.")
            return
        if not messagebox.askyesno(
            "Удаление", f"Удалить выбранную запись (ID={selected_id})?"
        ):
            return
        ok, msg = delete_entity(self.data_type, selected_id)
        if ok:
            self._refresh()
            messagebox.showinfo("Готово", msg)
        else:
            messagebox.showerror("Ошибка", msg)


class TemplateFieldManagerWindow(tk.Toplevel):
    def __init__(self, parent, default_applies_to: str = APPLIES_USER):
        super().__init__(parent)
        self.title("Поля и метки")
        self.geometry("940x560")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self._default_applies_to = default_applies_to
        self._build()
        self._reload_table()

    def _build(self):
        outer = ttk.Frame(self, padding=20)
        outer.pack(fill=tk.BOTH, expand=True)

        ttk.Label(outer, text="Добавить поле", style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(
            outer,
            text="Пример: добавьте поле 'Гражданство' для типа 'Пользователь' — получите метку вида {Ext_User_Citizenship}.",
            style="Subtitle.TLabel",
            wraplength=880,
            justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(4, 10))

        row = ttk.Frame(outer)
        row.pack(fill=tk.X, pady=(0, 12))
        ttk.Label(row, text="Название поля:", style="Card.TLabel").pack(
            side=tk.LEFT, padx=(0, 8)
        )
        self._new_name = ttk.Entry(row, width=38)
        self._new_name.pack(side=tk.LEFT, padx=(0, 12))
        ttk.Label(row, text="Таблица:", style="Card.TLabel").pack(
            side=tk.LEFT, padx=(0, 8)
        )
        self._scope_options = self._build_scope_options()
        self._scope_combo = ttk.Combobox(
            row,
            state="readonly",
            values=[label for _scope, label in self._scope_options],
            width=28,
        )
        self._scope_combo.pack(side=tk.LEFT, padx=(0, 12))
        self._select_default_scope()
        ttk.Button(
            row, text="Добавить поле", command=self._add_field, style="Accent.TButton"
        ).pack(side=tk.LEFT)

        lf = ttk.LabelFrame(outer, text="  Существующие поля  ", padding=(10, 8))
        lf.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        cols = ("id", "name", "tag", "scope")
        self._fields_tree = ttk.Treeview(
            lf, columns=cols, show="headings", height=14, selectmode=tk.BROWSE
        )
        self._fields_tree.heading("id", text="ID")
        self._fields_tree.column("id", width=60, anchor=tk.CENTER)
        self._fields_tree.heading("name", text="Название поля")
        self._fields_tree.column("name", width=220)
        self._fields_tree.heading("tag", text="Метка в шаблоне")
        self._fields_tree.column("tag", width=340)
        self._fields_tree.heading("scope", text="Тип")
        self._fields_tree.column("scope", width=160)
        sb = ttk.Scrollbar(lf, orient=tk.VERTICAL, command=self._fields_tree.yview)
        self._fields_tree.configure(yscrollcommand=sb.set)
        self._fields_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        bar = ttk.Frame(outer)
        bar.pack(fill=tk.X)
        ttk.Button(bar, text="Обновить список", command=self._reload_table).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Button(
            bar, text="Удалить выбранное поле", command=self._delete_selected
        ).pack(side=tk.LEFT)

    def _reload_table(self):
        for iid in self._fields_tree.get_children():
            self._fields_tree.delete(iid)
        for fid, name, ph, scope in list_template_fields():
            self._fields_tree.insert(
                "", tk.END, values=(fid, name, ph, APPLIES_LABELS.get(scope, scope))
            )

    def _add_field(self):
        scope = self._selected_scope()
        if not scope:
            messagebox.showwarning("Нет выбора", "Выберите таблицу для нового поля.")
            return
        ok, msg = add_template_field(self._new_name.get(), scope)
        if ok:
            messagebox.showinfo("Готово", msg)
            self._new_name.delete(0, tk.END)
            self._reload_table()
        else:
            messagebox.showerror("Ошибка", msg)

    def _build_scope_options(self) -> list[tuple[str, str]]:
        options = [
            (APPLIES_USER, APPLIES_LABELS.get(APPLIES_USER, "Пользователь")),
            (
                APPLIES_REAL_ESTATE,
                APPLIES_LABELS.get(APPLIES_REAL_ESTATE, "Недвижимость"),
            ),
            (APPLIES_VEHICLE, APPLIES_LABELS.get(APPLIES_VEHICLE, "Автомобиль")),
        ]
        for _tid, title, table_name, _fields in list_custom_tables():
            options.append((f"custom:{table_name}", f"{title} (пользовательская)"))
        return options

    def _select_default_scope(self):
        if not self._scope_options:
            return
        idx = 0
        for i, (scope, _label) in enumerate(self._scope_options):
            if scope == self._default_applies_to:
                idx = i
                break
        self._scope_combo.current(idx)

    def _selected_scope(self) -> str:
        idx = self._scope_combo.current()
        if idx < 0 or idx >= len(self._scope_options):
            return ""
        return self._scope_options[idx][0]

    def _delete_selected(self):
        sel = self._fields_tree.selection()
        if not sel:
            messagebox.showwarning("Нет выбора", "Выделите поле в таблице.")
            return
        fid = int(self._fields_tree.item(sel[0], "values")[0])
        if not messagebox.askyesno("Удаление", "Удалить поле и все его значения?"):
            return
        ok, msg = delete_template_field(fid)
        if ok:
            messagebox.showinfo("Готово", msg)
            self._reload_table()
        else:
            messagebox.showerror("Ошибка", msg)


class TagsViewerWindow(tk.Toplevel):
    def __init__(self, parent, applies_filter: str | None = None):
        super().__init__(parent)
        self._applies_filter = applies_filter
        self.title("Просмотр меток")
        self.geometry("980x560")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self._build()
        self._reload()

    def _build(self):
        outer = ttk.Frame(self, padding=16)
        outer.pack(fill=tk.BOTH, expand=True)
        ttk.Label(outer, text="Метки полей", style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(
            outer,
            text="Список всех меток, которые можно использовать в шаблонах документов.",
            style="Subtitle.TLabel",
        ).pack(anchor=tk.W, pady=(4, 10))

        cols = ("id", "name", "tag", "scope")
        self._tree = ttk.Treeview(
            outer, columns=cols, show="headings", height=18, selectmode=tk.BROWSE
        )
        for col, title, width in (
            ("id", "ID", 60),
            ("name", "Название поля", 240),
            ("tag", "Метка", 420),
            ("scope", "Тип", 160),
        ):
            self._tree.heading(col, text=title)
            self._tree.column(
                col, width=width, anchor=tk.W if col != "id" else tk.CENTER
            )
        vsb = ttk.Scrollbar(outer, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

    def _reload(self):
        for iid in self._tree.get_children():
            self._tree.delete(iid)
        seen: set[str] = set()
        idx = 0
        for name, placeholder, scope_title, scope_code in list_builtin_tag_rows():
            if self._applies_filter and scope_code != self._applies_filter:
                continue
            if placeholder in seen:
                continue
            seen.add(placeholder)
            idx += 1
            self._tree.insert(
                "", tk.END, values=(f"B{idx}", name, placeholder, scope_title)
            )

        for fid, name, placeholder, applies_to in list_template_fields():
            if self._applies_filter and applies_to != self._applies_filter:
                continue
            if placeholder in seen:
                continue
            seen.add(placeholder)
            scope_title = APPLIES_LABELS.get(
                applies_to,
                (
                    "Новая таблица"
                    if str(applies_to).startswith("custom:")
                    else applies_to
                ),
            )
            self._tree.insert("", tk.END, values=(fid, name, placeholder, scope_title))


class CustomTablesManagerWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Пользовательские таблицы")
        self.geometry("820x520")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self._build()
        self._reload()

    def _build(self):
        outer = ttk.Frame(self, padding=16)
        outer.pack(fill=tk.BOTH, expand=True)
        ttk.Label(outer, text="Пользовательские таблицы", style="Title.TLabel").pack(
            anchor=tk.W
        )
        ttk.Label(
            outer,
            text="Создавайте новые таблицы со своими полями. Они отображаются и редактируются как обычные списки.",
            style="Subtitle.TLabel",
            wraplength=780,
            justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(4, 10))

        cols = ("id", "title", "table")
        self._tree = ttk.Treeview(
            outer, columns=cols, show="headings", height=14, selectmode=tk.BROWSE
        )
        self._tree.heading("id", text="ID")
        self._tree.column("id", width=60, anchor=tk.CENTER)
        self._tree.heading("title", text="Название")
        self._tree.column("title", width=280)
        self._tree.heading("table", text="Техническое имя")
        self._tree.column("table", width=260)
        self._tree.pack(fill=tk.BOTH, expand=True)

        bar = ttk.Frame(outer)
        bar.pack(fill=tk.X, pady=(10, 0))
        ttk.Button(bar, text="Создать таблицу…", command=self._create).pack(
            side=tk.LEFT
        )
        ttk.Button(bar, text="Открыть таблицу", command=self._open).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        ttk.Button(bar, text="Удалить таблицу", command=self._delete).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        ttk.Button(bar, text="Обновить", command=self._reload).pack(side=tk.RIGHT)

    def _reload(self):
        for iid in self._tree.get_children():
            self._tree.delete(iid)
        for tid, title, table_name, _fields in list_custom_tables():
            self._tree.insert("", tk.END, values=(tid, title, table_name))

    def _selected(self):
        sel = self._tree.selection()
        if not sel:
            return None
        vals = self._tree.item(sel[0], "values")
        if not vals:
            return None
        tid = int(vals[0])
        for row in list_custom_tables():
            if row[0] == tid:
                return row
        return None

    def _create(self):
        wnd = NewCustomTableWindow(self)
        self.wait_window(wnd)
        self._reload()

    def _open(self):
        row = self._selected()
        if not row:
            messagebox.showwarning("Нет выбора", "Выберите таблицу в списке.")
            return
        _tid, title, table_name, fields = row
        CustomTableDataWindow(self, title, table_name, fields)

    def _delete(self):
        row = self._selected()
        if not row:
            messagebox.showwarning("Нет выбора", "Выберите таблицу в списке.")
            return
        tid, title, _table_name, _fields = row
        if not messagebox.askyesno("Удаление", f"Удалить таблицу '{title}' полностью?"):
            return
        ok, msg = delete_custom_table(tid)
        if ok:
            messagebox.showinfo("Готово", msg)
            self._reload()
        else:
            messagebox.showerror("Ошибка", msg)


class NewCustomTableWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Создание таблицы")
        self.geometry("700x360")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self._build()

    def _build(self):
        outer = ttk.Frame(self, padding=16)
        outer.pack(fill=tk.BOTH, expand=True)
        ttk.Label(outer, text="Новая таблица", style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(
            outer,
            text="Укажите название и список полей (каждое поле с новой строки).",
            style="Subtitle.TLabel",
        ).pack(anchor=tk.W, pady=(4, 10))

        f = ttk.LabelFrame(outer, text="  Параметры  ", padding=(12, 10))
        f.pack(fill=tk.BOTH, expand=True)
        ttk.Label(f, text="Название таблицы:", style="Card.TLabel").grid(
            row=0, column=0, sticky="e", padx=(0, 8), pady=6
        )
        self._title_entry = ttk.Entry(f, width=48)
        self._title_entry.grid(row=0, column=1, sticky="ew", pady=6)
        ttk.Label(f, text="Поля (по одному в строке):", style="Card.TLabel").grid(
            row=1, column=0, sticky="ne", padx=(0, 8), pady=6
        )
        self._fields_text = tk.Text(f, height=10, font=("Segoe UI", 10))
        self._fields_text.grid(row=1, column=1, sticky="nsew", pady=6)
        f.columnconfigure(1, weight=1)
        f.rowconfigure(1, weight=1)

        bar = ttk.Frame(outer)
        bar.pack(fill=tk.X, pady=(10, 0))
        ttk.Button(
            bar, text="Создать", command=self._create, style="Accent.TButton"
        ).pack(side=tk.RIGHT)

    def _create(self):
        title = self._title_entry.get()
        fields = [
            ln.strip()
            for ln in self._fields_text.get("1.0", tk.END).splitlines()
            if ln.strip()
        ]
        ok, msg = create_custom_table(title, fields)
        if ok:
            messagebox.showinfo("Готово", msg)
            self.destroy()
        else:
            messagebox.showerror("Ошибка", msg)


class CustomTableDataWindow(tk.Toplevel):
    def __init__(self, parent, title: str, table_name: str, fields: list[dict]):
        super().__init__(parent)
        self.table_title = title
        self.table_name = table_name
        self.fields = fields
        self.title(f"Таблица: {title}")
        self.geometry("980x620")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self._build()
        self._reload()

    def _build(self):
        outer = ttk.Frame(self, padding=16)
        outer.pack(fill=tk.BOTH, expand=True)
        top = ttk.Frame(outer)
        top.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(top, text="Данные из базы", style="Title.TLabel").pack(side=tk.LEFT)
        ttk.Button(
            top,
            text="Просмотр меток",
            command=lambda: TagsViewerWindow(
                self, applies_filter=f"custom:{self.table_name}"
            ),
        ).pack(side=tk.LEFT, padx=(12, 0))
        ttk.Button(top, text="Обновить", command=self._reload).pack(side=tk.RIGHT)
        ttk.Button(top, text="Удалить выбранную строку", command=self._delete).pack(
            side=tk.RIGHT, padx=(0, 10)
        )
        ttk.Button(
            top, text="Редактировать выбранную строку…", command=self._edit
        ).pack(side=tk.RIGHT, padx=(0, 10))
        ttk.Button(
            top, text="Добавить строку", command=self._add, style="Accent.TButton"
        ).pack(side=tk.RIGHT, padx=(0, 10))

        cols = ["id", *[f["column"] for f in self.fields]]
        self._display_names = {
            "id": "ID",
            **{f["column"]: f["name"] for f in self.fields},
        }
        self._tree = ttk.Treeview(
            outer, columns=cols, show="headings", selectmode=tk.BROWSE
        )
        for c in cols:
            self._tree.heading(c, text=self._display_names.get(c, c))
            self._tree.column(
                c,
                width=160 if c != "id" else 70,
                anchor=tk.W if c != "id" else tk.CENTER,
            )
        self._tree.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

    def _reload(self):
        for iid in self._tree.get_children():
            self._tree.delete(iid)
        rows = list_custom_rows(self.table_name, self.fields)
        for row in rows:
            self._tree.insert("", tk.END, values=row)

    def _selected_values(self):
        sel = self._tree.selection()
        if not sel:
            return None
        vals = self._tree.item(sel[0], "values")
        return vals if vals else None

    def _add(self):
        wnd = CustomRowEditorWindow(self, self.table_name, self.fields)
        self.wait_window(wnd)
        self._reload()

    def _edit(self):
        vals = self._selected_values()
        if not vals:
            messagebox.showwarning("Нет выбора", "Выберите строку в таблице.")
            return
        row_id = int(vals[0])
        initial = {
            f["column"]: (vals[idx + 1] if idx + 1 < len(vals) else "")
            for idx, f in enumerate(self.fields)
        }
        wnd = CustomRowEditorWindow(
            self, self.table_name, self.fields, row_id=row_id, initial=initial
        )
        self.wait_window(wnd)
        self._reload()

    def _delete(self):
        vals = self._selected_values()
        if not vals:
            messagebox.showwarning("Нет выбора", "Выберите строку в таблице.")
            return
        row_id = int(vals[0])
        if not messagebox.askyesno(
            "Удаление", f"Удалить выбранную запись (ID={row_id})?"
        ):
            return
        ok, msg = delete_custom_row(self.table_name, row_id)
        if ok:
            self._reload()
            messagebox.showinfo("Готово", msg)
        else:
            messagebox.showerror("Ошибка", msg)


class CustomRowEditorWindow(tk.Toplevel):
    def __init__(
        self,
        parent,
        table_name: str,
        fields: list[dict],
        row_id: int | None = None,
        initial: dict | None = None,
    ):
        super().__init__(parent)
        self.table_name = table_name
        self.fields = fields
        self.row_id = row_id
        self.initial = initial or {}
        self._entries: dict[str, ttk.Entry] = {}
        self.title("Редактирование строки" if row_id is not None else "Новая строка")
        self.geometry("720x520")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self._build()

    def _build(self):
        outer = ttk.Frame(self, padding=16)
        outer.pack(fill=tk.BOTH, expand=True)
        wrap = ttk.Frame(outer)
        wrap.pack(fill=tk.BOTH, expand=True)
        canvas = tk.Canvas(wrap, highlightthickness=0, bg=COLORS["canvas_bg"])
        vsb = ttk.Scrollbar(wrap, orient=tk.VERTICAL, command=canvas.yview)
        inner = ttk.Frame(canvas, padding=(12, 8))
        inner.bind(
            "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        cw = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(cw, width=e.width))
        canvas.configure(yscrollcommand=vsb.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        for idx, f in enumerate(self.fields):
            name = str(f.get("name") or f.get("column"))
            col = str(f.get("column"))
            ttk.Label(inner, text=name, style="Card.TLabel").grid(
                row=idx, column=0, sticky="e", padx=(0, 10), pady=5
            )
            ent = ttk.Entry(inner, width=56)
            ent.grid(row=idx, column=1, sticky="ew", pady=5)
            ent.insert(0, str(self.initial.get(col, "")))
            self._entries[col] = ent
        inner.columnconfigure(1, weight=1)

        bar = ttk.Frame(outer)
        bar.pack(fill=tk.X, pady=(10, 0))
        ttk.Button(
            bar, text="Сохранить", command=self._save, style="Accent.TButton"
        ).pack(side=tk.RIGHT)

    def _save(self):
        payload = {col: ent.get() for col, ent in self._entries.items()}
        if self.row_id is None:
            ok, msg = insert_custom_row(self.table_name, payload)
        else:
            ok, msg = update_custom_row(self.table_name, self.row_id, payload)
        if ok:
            self.destroy()
        else:
            messagebox.showerror("Ошибка", msg)


if __name__ == "__main__":
    MainApp().mainloop()
