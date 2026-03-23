import re
from datetime import datetime
from typing import Optional


def clean_amount(amount_str: Optional[str]) -> Optional[int]:
    """Limpia un string de monto y lo convierte a entero"""
    if not amount_str:
        return None
    cleaned_str = re.sub(r"[\$\.]", "", amount_str).strip()
    try:
        return int(cleaned_str)
    except ValueError:
        return None


def normalize_date(date_str: Optional[str]) -> Optional[str]:
    """Convierte fecha a formato YYYY-MM-DD"""
    if not date_str:
        return None

    date_str = date_str.strip()

    months = {
        "enero": "01",
        "febrero": "02",
        "marzo": "03",
        "abril": "04",
        "mayo": "05",
        "junio": "06",
        "julio": "07",
        "agosto": "08",
        "septiembre": "09",
        "octubre": "10",
        "noviembre": "11",
        "diciembre": "12",
    }

    match_long = re.search(r"(\d{1,2}) de (\w+) de (\d{4})", date_str.lower())
    if match_long:
        day, month_name, year = match_long.groups()
        month_number = months.get(month_name)
        if month_number:
            return f"{year}-{month_number}-{int(day):02d}"

    try:
        dt = datetime.strptime(date_str, "%d-%m-%Y")
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        pass

    return date_str


def get_first_match(pattern: str, text: str, flags: int = 0) -> Optional[str]:
    """Busca un patrón y devuelve el primer grupo de captura"""
    match = re.search(pattern, text, flags)
    return match.group(1).strip() if match else None
