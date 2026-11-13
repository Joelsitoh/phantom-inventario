"""Errores propios del negocio (PLAN_SISTEMA sección 6).

Los servicios los lanzan; las vistas los capturan y muestran `mensaje` en pantalla.
Si se indica `campo`, la pantalla muestra el mensaje junto a ese campo del formulario.
"""


class ErrorDeNegocio(Exception):
    """Error base: una regla del negocio impide la operación."""

    def __init__(self, mensaje, campo=None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.campo = campo


class StockInsuficiente(ErrorDeNegocio):
    """RN03: el stock no puede quedar negativo."""


class DatosNoValidos(ErrorDeNegocio):
    """Los datos ingresados no cumplen las validaciones."""
