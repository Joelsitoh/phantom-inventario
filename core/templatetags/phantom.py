"""Filtros de plantilla propios de PHANTOM."""

from django import template

register = template.Library()


@register.filter
def opcion_activa(ruta_actual, url_opcion):
    """Marca la opción del menú si la pantalla actual es ella o una de sus subpantallas (ej. «Nuevo»)."""
    if url_opcion == "/":
        return ruta_actual == "/"
    return ruta_actual.startswith(url_opcion)


@register.filter
def soles(valor):
    """Dinero con el formato usado en Perú: «S/ 2,499.90» (punto decimal, coma de miles)."""
    if valor in (None, ""):
        return ""
    return f"S/ {valor:,.2f}"
