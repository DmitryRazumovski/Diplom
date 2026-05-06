from .database import init_db
from .gui import MainApp
from .template_paths import ensure_default_templates


def run():
    init_db()
    ensure_default_templates()
    MainApp().mainloop()
