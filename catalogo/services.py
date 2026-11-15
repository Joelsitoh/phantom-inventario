"""Servicios del catálogo (capa de control): CUS04 Categorías y CUS05–CUS08 Productos."""

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Q

from core.errores import DatosNoValidos
from core.services import filtrar_por_estado
from core.validaciones import CANTIDAD_MAXIMA, MONTO_MAXIMO
from inventario.services import asegurar_existencias_de_producto

from .models import Categoria, Plataforma, Producto

MENSAJE_CODIGO_REPETIDO = "El código ya está registrado."  # CUS05 flujo alterno 4.2


# ---------------------------------------------------------------------------
# CUS04 Gestionar categorías
# ---------------------------------------------------------------------------

def listar_categorias(texto="", estado="todos"):
    categorias = Categoria.objects.all()
    if texto:
        categorias = categorias.filter(Q(nombre__unaccent__icontains=texto) | Q(descripcion__unaccent__icontains=texto))
    return filtrar_por_estado(categorias, estado)


def _validar_nombre_categoria(nombre, actual=None):
    nombre = (nombre or "").strip()
    if not nombre:
        raise DatosNoValidos("Ingrese el nombre de la categoría.", campo="nombre")
    repetidas = Categoria.objects.filter(nombre__iexact=nombre)
    if actual is not None:
        repetidas = repetidas.exclude(pk=actual.pk)
    if repetidas.exists():
        raise DatosNoValidos("Ya existe una categoría con ese nombre.", campo="nombre")
    return nombre


def registrar_categoria(datos, usuario):
    nombre = _validar_nombre_categoria(datos.get("nombre"))
    return Categoria.objects.create(nombre=nombre, descripcion=datos.get("descripcion", "").strip(), activo=True)


def modificar_categoria(categoria, datos, usuario):
    categoria.nombre = _validar_nombre_categoria(datos.get("nombre"), actual=categoria)
    categoria.descripcion = datos.get("descripcion", "").strip()
    categoria.save(update_fields=["nombre", "descripcion"])
    return categoria


def cambiar_estado_categoria(categoria, activo, usuario):
    """Una categoría inactiva ya no se ofrece para productos nuevos; sus productos no cambian."""
    categoria.activo = activo
    categoria.save(update_fields=["activo"])
    return categoria


# ---------------------------------------------------------------------------
# CUS05 Registrar producto · CUS06 Listar · CUS07 Modificar · CUS08 Desactivar
# ---------------------------------------------------------------------------

def listar_productos(texto="", estado="todos"):
    """CUS06: busca por código, nombre, marca o categoría."""
    productos = Producto.objects.select_related("categoria")
    if texto:
        productos = productos.filter(
            Q(codigo__unaccent__icontains=texto) | Q(nombre__unaccent__icontains=texto)
            | Q(marca__unaccent__icontains=texto) | Q(categoria__nombre__unaccent__icontains=texto)
        )
    return filtrar_por_estado(productos, estado)


def _validar_datos_producto(datos, actual=None):
    """CUS05 paso 4 / flujo alterno 4.1: valida los datos (también los revisa la base, PLAN 1.1)."""
    for campo, nombre in (("nombre", "el nombre"), ("marca", "la marca")):
        if not (datos.get(campo) or "").strip():
            raise DatosNoValidos(f"Ingrese {nombre}.", campo=campo)
    categoria = datos.get("categoria")
    if categoria is None:
        raise DatosNoValidos("Seleccione la categoría.", campo="categoria")
    cambia_categoria = actual is None or actual.categoria_id != categoria.pk
    if cambia_categoria and not categoria.activo:
        raise DatosNoValidos("La categoría está inactiva.", campo="categoria")
    if datos.get("plataforma") not in Plataforma.values:
        raise DatosNoValidos("Seleccione una plataforma de la lista.", campo="plataforma")
    precio, costo, minimo = datos.get("precio_venta"), datos.get("costo"), datos.get("stock_minimo")
    if precio is None or Decimal(precio) <= 0:
        raise DatosNoValidos("El precio de venta debe ser mayor que 0.", campo="precio_venta")
    if costo is None or Decimal(costo) < 0:
        raise DatosNoValidos("El costo no puede ser negativo.", campo="costo")
    if minimo is None or int(minimo) < 0:
        raise DatosNoValidos("El stock mínimo no puede ser negativo.", campo="stock_minimo")
    if Decimal(precio) > MONTO_MAXIMO or Decimal(costo) > MONTO_MAXIMO:
        campo = "precio_venta" if Decimal(precio) > MONTO_MAXIMO else "costo"
        raise DatosNoValidos("El monto no puede ser mayor que S/ 99,999.99.", campo=campo)
    if int(minimo) > CANTIDAD_MAXIMA:
        raise DatosNoValidos(f"El stock mínimo no puede ser mayor que {CANTIDAD_MAXIMA}.", campo="stock_minimo")
    if Decimal(precio) < Decimal(costo):   # vender por debajo del costo casi siempre es un error de digitación
        raise DatosNoValidos("El precio de venta no puede ser menor que el costo.", campo="precio_venta")


def registrar_producto(datos, usuario):
    """c_RegistrarProducto (CUS05): valida, verifica código único, guarda activo y crea stock 0 por sede."""
    codigo = (datos.get("codigo") or "").strip()
    if not codigo:
        raise DatosNoValidos("Ingrese el código.", campo="codigo")
    _validar_datos_producto(datos)
    if Producto.objects.filter(codigo__iexact=codigo).exists():          # flujo alterno 4.2
        raise DatosNoValidos(MENSAJE_CODIGO_REPETIDO, campo="codigo")
    try:
        with transaction.atomic():
            producto = Producto.objects.create(
                codigo=codigo, nombre=datos["nombre"].strip(), descripcion=(datos.get("descripcion") or "").strip(),
                categoria=datos["categoria"], plataforma=datos["plataforma"], marca=datos["marca"].strip(),
                precio_venta=datos["precio_venta"], costo=datos["costo"], stock_minimo=datos["stock_minimo"],
                activo=True,
            )
            asegurar_existencias_de_producto(producto)   # nace con stock 0 en todas las sedes (README 5.6)
    except IntegrityError:  # otro usuario registró el mismo código en el mismo instante
        raise DatosNoValidos(MENSAJE_CODIGO_REPETIDO, campo="codigo")
    return producto


def modificar_producto(producto, datos, usuario):
    """CUS07: el código no se cambia; el stock tampoco (solo cambia con movimientos)."""
    _validar_datos_producto(datos, actual=producto)
    producto.nombre = datos["nombre"].strip()
    producto.descripcion = (datos.get("descripcion") or "").strip()
    producto.categoria = datos["categoria"]
    producto.plataforma = datos["plataforma"]
    producto.marca = datos["marca"].strip()
    producto.precio_venta = datos["precio_venta"]
    producto.costo = datos["costo"]
    producto.stock_minimo = datos["stock_minimo"]
    producto.save(update_fields=["nombre", "descripcion", "categoria", "plataforma", "marca",
                                 "precio_venta", "costo", "stock_minimo"])
    return producto


def cambiar_estado_producto(producto, activo, usuario):
    """CUS08 Desactivar (y volver a activar). Un producto inactivo no se vende ni se compra; su historial queda."""
    producto.activo = activo
    producto.save(update_fields=["activo"])
    return producto
