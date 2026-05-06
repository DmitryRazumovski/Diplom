# helpers.py (дополненная версия)
from docx2pdf import convert
from datetime import datetime

def get_current_date():
    return datetime.now().strftime("%d.%m.%Y")

def convert_docx_to_pdf(input_path, output_path):
    try:
        convert(input_path, output_path)
        return True, "Конвертация в PDF выполнена успешно"
    except Exception as e:
        return False, f"Ошибка конвертации: {str(e)}"