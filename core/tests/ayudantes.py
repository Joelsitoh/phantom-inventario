"""Datos mínimos para las pruebas automáticas (no son los datos de demostración)."""

from decimal import Decimal

from catalogo.models import Categoria, Plataforma, Producto
from core.models import Rol, Sede, Usuario

CLAVE_PRUEBA = "ClavePrueba.2026"


def crear_sede(codigo="TRU", nombre="Trujillo"):
    return Sede.objects.create(codigo=codigo, nombre=nombre, direccion="Av. Principal 123", ciudad=nombre)


def crear_usuario(rol, sede=None, username=None, dni=None, **extra):
    username = username or rol.lower()
    dni = dni or str(10000000 + Usuario.objects.count() + 1)
    return Usuario.objects.create_user(
        username=username, password=CLAVE_PRUEBA, dni=dni, rol=rol, sede=sede,
        first_name=extra.pop("first_name", username.capitalize()), last_name="Prueba", **extra,
    )


def crear_usuarios_por_rol(sede):
    """Un usuario de cada rol. Vendedor y Almacenero con sede (RN14)."""
    return {
        Rol.ADMINISTRADOR: crear_usuario(Rol.ADMINISTRADOR),
        Rol.VENDEDOR: crear_usuario(Rol.VENDEDOR, sede),
        Rol.ALMACENERO: crear_usuario(Rol.ALMACENERO, sede),
        Rol.COMPRAS: crear_usuario(Rol.COMPRAS),
    }


def crear_categoria(nombre="Videojuegos"):
    return Categoria.objects.create(nombre=nombre)


def crear_producto(codigo="7501", categoria=None, **campos):
    datos = {
        "nombre": "Juego de prueba", "plataforma": Plataforma.PLAYSTATION, "marca": "Sony",
        "precio_venta": Decimal("199.90"), "costo": Decimal("150.00"), "stock_minimo": 3,
    }
    datos.update(campos)
    return Producto.objects.create(codigo=codigo, categoria=categoria or crear_categoria(), **datos)
