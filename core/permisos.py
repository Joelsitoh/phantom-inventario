"""Seguridad por rol (PLAN_SISTEMA sección 5).

- `rol_requerido(...)`: decorador que se pone en CADA vista (RNF03: el rol se valida
  en cada operación, no solo en el menú). Si el rol no corresponde → página 403.
- `MENU`: opciones del menú y qué roles las ven (RF03). Es la tabla de la sección 5.
  Las pruebas comprueban que el menú y los decoradores digan lo mismo.
"""

from dataclasses import dataclass
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.urls import reverse

from .models import Rol

ADMIN = Rol.ADMINISTRADOR
VENDEDOR = Rol.VENDEDOR
ALMACENERO = Rol.ALMACENERO
COMPRAS = Rol.COMPRAS
TODOS = (ADMIN, VENDEDOR, ALMACENERO, COMPRAS)

MENSAJE_SIN_PERMISO = "No tiene permiso para usar esta opción."


def rol_requerido(*roles):
    """Permite entrar a la vista solo a los usuarios con alguno de los `roles`."""
    if not roles:
        raise ValueError("Indique al menos un rol.")

    def decorador(vista):
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            if not request.user.is_authenticated:  # RNF02 (respaldo del middleware)
                return redirect_to_login(request.get_full_path())
            if request.user.rol not in roles:  # RNF03
                raise PermissionDenied(MENSAJE_SIN_PERMISO)
            return vista(request, *args, **kwargs)

        envoltura.roles_permitidos = tuple(roles)
        return envoltura

    return decorador


@dataclass(frozen=True)
class OpcionMenu:
    grupo: str
    texto: str
    casos: str  # casos de uso que atiende la opción
    url: str  # nombre de la URL
    roles: tuple
    icono: str = "bi-circle"


# Tabla de la sección 5 del plan. El orden es el del menú.
MENU = [
    OpcionMenu("General", "Inicio", "", "core:principal", TODOS, "bi-house"),
    OpcionMenu("General", "Consultar stock", "CUS10", "inventario:consultar_stock", TODOS, "bi-search"),
    # Administrador
    OpcionMenu("Administración", "Usuarios", "CUS02", "core:usuarios", (ADMIN,), "bi-people"),
    OpcionMenu("Administración", "Sedes", "CUS03", "core:sedes", (ADMIN,), "bi-shop"),
    OpcionMenu("Administración", "Categorías", "CUS04", "catalogo:categorias", (ADMIN,), "bi-tags"),
    OpcionMenu("Administración", "Productos", "CUS05–CUS08", "catalogo:productos", (ADMIN,), "bi-controller"),
    # Vendedor
    OpcionMenu("Ventas", "Registrar venta", "CUS12, CUS13", "ventas:registrar_venta", (VENDEDOR,), "bi-cart"),
    # Encargado de Compras
    OpcionMenu("Compras", "Proveedores", "CUS09", "compras:proveedores", (COMPRAS,), "bi-truck"),
    OpcionMenu("Compras", "Órdenes de compra", "CUS16–CUS18", "compras:ordenes", (COMPRAS,), "bi-receipt"),
    # Almacenero y Compras
    OpcionMenu("Almacén", "Alertas de stock mínimo", "CUS14", "inventario:alertas", (ALMACENERO, COMPRAS), "bi-exclamation-triangle"),
    # Almacenero
    OpcionMenu("Almacén", "Solicitudes de reposición", "CUS15", "compras:solicitudes", (ALMACENERO,), "bi-clipboard-plus"),
    OpcionMenu("Almacén", "Recepción de mercadería", "CUS19", "compras:recepcion", (ALMACENERO,), "bi-box-arrow-in-down"),
    OpcionMenu("Almacén", "Ajuste de inventario", "CUS20", "inventario:ajuste", (ALMACENERO,), "bi-sliders"),
    OpcionMenu("Almacén", "Transferencias", "CUS21, CUS22", "inventario:transferencias", (ALMACENERO,), "bi-arrow-left-right"),
    # Administrador y Almacenero
    OpcionMenu("Consultas", "Movimientos de inventario", "CUS23", "inventario:movimientos", (ADMIN, ALMACENERO), "bi-list-columns"),
    # Administrador
    OpcionMenu("Consultas", "Reportes de inventario", "CUS24, CUS25", "reportes:reportes", (ADMIN,), "bi-bar-chart"),
]


def opciones_de_menu(usuario):
    """Devuelve [(grupo, [opciones...]), ...] solo con lo que el rol del usuario puede ver (RF03)."""
    if not getattr(usuario, "is_authenticated", False):
        return []
    grupos = {}
    for opcion in MENU:
        if usuario.rol in opcion.roles:
            grupos.setdefault(opcion.grupo, []).append(
                {"texto": opcion.texto, "casos": opcion.casos, "url": reverse(opcion.url),
                 "nombre_url": opcion.url, "icono": opcion.icono}
            )
    return list(grupos.items())
