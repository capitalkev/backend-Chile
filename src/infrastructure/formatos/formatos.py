from datetime import datetime


def format_chilean_number(number, decimals=0):
    """
    Formatea un número con el formato chileno: punto para miles, coma para decimales

    Args:
        number: Número a formatear
        decimals: Cantidad de decimales (default 0)

    Returns:
        String formateado con formato chileno
    """
    try:
        num_float = float(number)

        # Formatear con separador de miles
        if decimals > 0:
            formatted = f"{num_float:,.{decimals}f}"
        else:
            formatted = f"{num_float:,.0f}"

        # Cambiar coma por punto (miles) y punto por coma (decimales)
        # Primero guardamos los decimales si existen
        if "." in formatted:
            parts = formatted.split(".")
            integer_part = parts[0].replace(",", ".")
            decimal_part = parts[1]
            return f"{integer_part},{decimal_part}"
        else:
            return formatted.replace(",", ".")
    except (ValueError, TypeError):
        return str(number)


def format_date_short(date_str: str) -> str:
    """
    Convierte una fecha en formato YYYY-MM-DD a DD-MMM (ej: 02-oct)

    Args:
        date_str: Fecha en formato YYYY-MM-DD

    Returns:
        Fecha formateada como DD-MMM
    """
    if not date_str or date_str == "N/A":
        return "N/A"

    meses = {
        1: "ene", 2: "feb", 3: "mar", 4: "abr", 
        5: "may", 6: "jun", 7: "jul", 8: "ago", 
        9: "sep", 10: "oct", 11: "nov", 12: "dic",
    }

    try:
        fecha = datetime.strptime(date_str, "%Y-%m-%d")
        
        dia = fecha.day
        mes = meses[fecha.month]

        return f"{dia:02d}-{mes}"
        
    except (ValueError, TypeError, KeyError):
        # ValueError: Si el formato de string no coincide con %Y-%m-%d
        # TypeError: Si date_str no es un string
        # KeyError: Si el número de mes no existe en el dict (improbable con strptime)
        return date_str


def normalizar_rut(rut: str) -> str:
    """
    Normaliza un RUT para comparación (quita puntos y dígito verificador).
    Solo deja el número del RUT sin el dígito verificador.

    Args:
        rut: RUT en cualquier formato (ej: "12.345.678-9", "12345678-9", "12345678")

    Returns:
        str: RUT sin puntos, sin guión, sin dígito verificador (ej: "12345678")
    """
    rut_limpio = rut.replace(".", "").strip()

    if "-" in rut_limpio:
        rut_limpio = rut_limpio.split("-")[0]

    return rut_limpio.upper()

def format_amount_with_mm(amount):
        """
        Formatea números grandes con MM para millones (solo si >= 1,000,000)
        Usa formato chileno: punto para miles, coma para decimales

        Args:
            amount: Monto a formatear

        Returns:
            String formateado con $ y MM si corresponde
        """
        try:
            amount_float = float(amount)
            if amount_float >= 1_000_000:
                millions = amount_float / 1_000_000
                # Formatear millones con una decimal
                millions_formatted = format_chilean_number(millions, decimals=1)
                return f"${millions_formatted}MM"
            else:
                return f"${format_chilean_number(amount_float)}"

        except (ValueError, TypeError):
            return f"${amount}"