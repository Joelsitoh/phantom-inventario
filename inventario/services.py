"""Núcleo de inventario (PLAN_SISTEMA sección 6) y CUS10 Consultar stock.

REGLA DE ORO: el stock SOLO se modifica en `actualizar_stock()`. Ahí mismo se crea el
movimiento, así es imposible un cambio de stock sin movimiento (RN05, RF05) o un stock
negativo (RN03). Ningún otro código del sistema escribe ProductoSede.stock.
"""

from django.db import transaction
from django.db.models import Q

from catalogo.models import Producto
from core.errores import DatosNoValidos, StockInsuficiente
from core.models import Sede

from .models import (
    TIPOS_AJUSTE, TIPOS_ENTRADA, MotivoAjuste, MovimientoInventario, ProductoSede, TipoMovimiento,
)

LIMITE_RESULTADOS = 200  # CUS10: tope de filas por consulta (RNF04, respuesta rápida)


# ---------------------------------------------------------------------------
# Lectura
# ---------------------------------------------------------------------------

def stock_en_sede(producto, sede):
    """Stock actual de un producto en una sede (0 si aún no tiene fila)."""
    fila = ProductoSede.objects.filter(producto=producto, sede=sede).values_list("stock", flat=True).first()
    return fila or 0


def verificar_stock(producto, sede, cantidad):
    """c_VerificarStock (CUS11). Devuelve (stock_disponible, alcanza). No modifica nada."""
    disponible = stock_en_sede(producto, sede)
    return disponible, cantidad <= disponible


def esta_en_stock_minimo(stock, stock_minimo):
    """Regla de alerta (CUS10 y CUS14): el producto está en mínimo si su stock no supera el mínimo."""
    return stock <= stock_minimo


def buscar_producto(texto):
    """Productos ACTIVOS cuyo código es igual al texto o cuyo nombre lo contiene."""
    texto = (texto or "").strip()
    productos = Producto.objects.filter(activo=True).select_related("categoria")
    if not texto:
        return productos.none()
    return productos.filter(Q(codigo__iexact=texto) | Q(nombre__icontains=texto))


# ---------------------------------------------------------------------------
# Escritura: el único lugar donde cambia el stock
# ---------------------------------------------------------------------------

def actualizar_stock(producto, sede, cantidad, tipo, usuario, documento_referencia, motivo=None):
    """c_ActualizarStock. Suma (entradas) o resta (salidas) `cantidad` y registra el movimiento.

    Devuelve el MovimientoInventario creado. Lanza StockInsuficiente si el stock quedaría
    negativo y DatosNoValidos si los datos no tienen sentido. Si se llama dentro de otra
    transacción (una venta, una recepción...), un error deshace TODA la operación (RNF08).
    """
    if not isinstance(cantidad, int) or isinstance(cantidad, bool) or cantidad <= 0:
        raise DatosNoValidos("La cantidad debe ser un número entero mayor que cero.")
    if tipo not in TipoMovimiento.values:
        raise DatosNoValidos("Tipo de movimiento no válido.")
    if tipo in TIPOS_AJUSTE:
        if motivo not in MotivoAjuste.values:
            raise DatosNoValidos("Indique el motivo del ajuste.")
    elif motivo is not None:
        raise DatosNoValidos("El motivo solo se indica en los ajustes.")
    if not documento_referencia:
        raise DatosNoValidos("Falta el documento de referencia del movimiento.")

    with transaction.atomic():
        # Por seguridad: si la fila no existe (producto o sede nuevos), se crea con stock 0.
        ProductoSede.objects.get_or_create(producto=producto, sede=sede)
        # 1. Bloquea la fila: otro usuario que quiera cambiar este stock espera a que terminemos (RNF08).
        fila = ProductoSede.objects.select_for_update().get(producto=producto, sede=sede)

        # 2. Calcula el nuevo stock.
        nuevo_stock = fila.stock + cantidad if tipo in TIPOS_ENTRADA else fila.stock - cantidad

        # 3. RN03: nunca negativo.
        if nuevo_stock < 0:
            raise StockInsuficiente(
                f"Stock insuficiente de «{producto.nombre}» en {sede}: hay {fila.stock} y se necesitan {cantidad}."
            )

        # 4. Guarda el stock y su movimiento (RN05).
        fila.stock = nuevo_stock
        fila.save(update_fields=["stock"])
        return MovimientoInventario.objects.create(
            tipo=tipo, producto=producto, sede=sede, cantidad=cantidad, stock_resultante=nuevo_stock,
            motivo=motivo, documento_referencia=documento_referencia, usuario=usuario,
        )


def asegurar_existencias_de_producto(producto):
    """Producto nuevo: fila de stock 0 en cada sede activa (PLAN 4). Lo usará registrar_producto (E4)."""
    for sede in Sede.objects.filter(activo=True):
        ProductoSede.objects.get_or_create(producto=producto, sede=sede)


def asegurar_existencias_de_sede(sede):
    """Sede nueva: fila de stock 0 para cada producto (PLAN 4). Lo usará el registro de sedes (E4)."""
    for producto in Producto.objects.all():
        ProductoSede.objects.get_or_create(producto=producto, sede=sede)


# ---------------------------------------------------------------------------
# CUS10 Consultar stock
# ---------------------------------------------------------------------------

def consultar_stock(usuario, texto=None, categoria=None):
    """CUS10: stock de los productos activos en cada sede activa.

    La sede del usuario va primero (Vendedor y Almacenero); las demás se muestran como
    referencia, solo lectura. Cada celda indica si está en stock mínimo.
    """
    texto = (texto or "").strip()
    productos = buscar_producto(texto) if texto else Producto.objects.filter(activo=True).select_related("categoria")
    if categoria is not None:
        productos = productos.filter(categoria=categoria)
    productos = list(productos.order_by("nombre", "codigo")[: LIMITE_RESULTADOS + 1])
    recortado = len(productos) > LIMITE_RESULTADOS
    productos = productos[:LIMITE_RESULTADOS]

    sedes = list(Sede.objects.filter(activo=True).order_by("nombre"))
    sede_propia = None if usuario.ve_todas_las_sedes else usuario.sede
    if sede_propia is not None:
        sedes = [sede_propia] + [s for s in sedes if s.pk != sede_propia.pk]

    stocks = {
        (p, s): st
        for p, s, st in ProductoSede.objects.filter(producto__in=productos, sede__in=sedes)
        .values_list("producto_id", "sede_id", "stock")
    }
    filas = []
    for producto in productos:
        celdas = []
        for sede in sedes:
            stock = stocks.get((producto.pk, sede.pk), 0)
            celdas.append({"sede": sede, "stock": stock,
                           "en_minimo": esta_en_stock_minimo(stock, producto.stock_minimo)})
        filas.append({"producto": producto, "celdas": celdas, "total": sum(c["stock"] for c in celdas)})

    return {"sedes": sedes, "sede_propia": sede_propia, "filas": filas, "recortado": recortado,
            "limite": LIMITE_RESULTADOS}
