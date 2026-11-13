"""Errores propios del negocio (PLAN_SISTEMA sección 6).

Los servicios los lanzan; las vistas los capturan y muestran `mensaje` en pantalla.
"""


class ErrorDeNegocio(Exception):
    """Error base: una regla del negocio impide la operación."""

    def __init__(self, mensaje):
        super().__init__(mensaje)
        self.mensaje = mensaje


class StockInsuficiente(ErrorDeNegocio):
    """RN03: el stock no puede quedar negativo."""


class DatosNoValidos(ErrorDeNegocio):
    """Los datos ingresados no cumplen las validaciones."""
