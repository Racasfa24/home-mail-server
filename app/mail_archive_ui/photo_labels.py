MONTHS = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)


def month_label(day):
    return f"{MONTHS[day.month - 1].capitalize()} {day.year}" if day else "Sin fecha"
