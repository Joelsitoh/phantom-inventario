"""Límites comunes de cantidades y montos (pruebas de valores límite).

Sin estos límites, un número enorme escrito a mano llegaba a la base de datos y la pantalla
fallaba con un error del servidor. Con ellos el usuario ve un mensaje claro junto al campo.
"""

from decimal import Decimal

from .errores import DatosNoValidos

CANTIDAD_MAXIMA = 9999                      # unidades por línea, ajuste o mínimo de stock
MONTO_MAXIMO = Decimal("99999.99")          # precio o costo unitario (S/)
TOTAL_MAXIMO = Decimal("99999999.99")       # lo que cabe en el total de un documento

MSJ_CANTIDAD = f"La cantidad no puede ser mayor que {CANTIDAD_MAXIMA}."
MSJ_MONTO = "El monto no puede ser mayor que S/ 99,999.99."


def validar_cantidad(cantidad, campo="cantidad"):
    """Entero de 1 a CANTIDAD_MAXIMA."""
    if not isinstance(cantidad, int) or isinstance(cantidad, bool) or cantidad <= 0:
        raise DatosNoValidos("La cantidad debe ser un número entero mayor que cero.", campo=campo)
    if cantidad > CANTIDAD_MAXIMA:
        raise DatosNoValidos(MSJ_CANTIDAD, campo=campo)
    return cantidad


def validar_total(total):
    if total > TOTAL_MAXIMO:
        raise DatosNoValidos("El total supera el máximo permitido (S/ 99,999,999.99). Divida el documento en dos.")
    return total
