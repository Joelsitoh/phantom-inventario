"""Núcleo de inventario (PLAN_SISTEMA sección 6) y CUS10 Consultar stock.

REGLA DE ORO: el stock SOLO se modifica en `actualizar_stock()`. Ahí mismo se crea el
movimiento, así es imposible un cambio de stock sin movimiento (RN05, RF05) o un stock
negativo (RN03). Ningún otro código del sistema escribe ProductoSede.stock.
"""

from django.db import transaction
from django.db.models import F, Q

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


# ---------------------------------------------------------------------------
# CUS20 Registrar ajuste de inventario  (c_RegistrarAjuste)
# ---------------------------------------------------------------------------

TIPOS_DE_AJUSTE = {TipoMovimiento.AJUSTE_POSITIVO: "Positivo (aumenta el stock)",
                   TipoMovimiento.AJUSTE_NEGATIVO: "Negativo (disminuye el stock)"}

# PLAN 7.5: el motivo limita el tipo de ajuste. None = admite los dos.
TIPO_PERMITIDO_POR_MOTIVO = {
    MotivoAjuste.INVENTARIO_INICIAL: TipoMovimiento.AJUSTE_POSITIVO,
    MotivoAjuste.MERMA: TipoMovimiento.AJUSTE_NEGATIVO,
    MotivoAjuste.PRODUCTO_DANADO: TipoMovimiento.AJUSTE_NEGATIVO,
    MotivoAjuste.PERDIDA: TipoMovimiento.AJUSTE_NEGATIVO,
    MotivoAjuste.DIFERENCIA_CONTEO: None,
}


def registrar_ajuste(almacenero, producto, tipo, cantidad, motivo):
    """c_RegistrarAjuste (CUS20). Ajusta el stock del producto en la sede del almacenero (RN14).

    Flujo alterno 6.1 → DatosNoValidos. Flujo alterno 6.2 → StockInsuficiente
    («El ajuste supera el stock actual»). Devuelve el movimiento creado.
    """
    sede = getattr(almacenero, "sede", None)
    if sede is None:
        raise DatosNoValidos("Solo un almacenero con sede asignada puede registrar ajustes.")
    if producto is None or not producto.activo:
        raise DatosNoValidos("Seleccione un producto activo.", campo="producto")
    if tipo not in TIPOS_DE_AJUSTE:
        raise DatosNoValidos("Seleccione si el ajuste es positivo o negativo.", campo="tipo")
    if not isinstance(cantidad, int) or isinstance(cantidad, bool) or cantidad <= 0:
        raise DatosNoValidos("La cantidad debe ser un número entero mayor que cero.", campo="cantidad")
    if motivo not in MotivoAjuste.values:
        raise DatosNoValidos("Seleccione el motivo del ajuste.", campo="motivo")
    permitido = TIPO_PERMITIDO_POR_MOTIVO[motivo]
    if permitido is not None and permitido != tipo:
        nombre_motivo = MotivoAjuste(motivo).label
        sentido = "positivos" if permitido == TipoMovimiento.AJUSTE_POSITIVO else "negativos"
        raise DatosNoValidos(f"El motivo «{nombre_motivo}» solo admite ajustes {sentido}.", campo="motivo")

    mensaje_62 = "El ajuste supera el stock actual: hay {} unidad{} en {}."
    if tipo == TipoMovimiento.AJUSTE_NEGATIVO:
        actual = stock_en_sede(producto, sede)
        if cantidad > actual:                                                     # flujo alterno 6.2
            raise StockInsuficiente(mensaje_62.format(actual, "" if actual == 1 else "es", sede), campo="cantidad")
    try:
        return actualizar_stock(producto, sede, cantidad, tipo, almacenero, "AJUSTE", motivo)
    except StockInsuficiente:
        # Otro usuario cambió el stock justo antes (RNF08): se informa con el mismo mensaje del 6.2.
        actual = stock_en_sede(producto, sede)
        raise StockInsuficiente(mensaje_62.format(actual, "" if actual == 1 else "es", sede), campo="cantidad")


def ultimos_ajustes(sede, cantidad=5):
    """Últimos ajustes de la sede, para mostrarlos debajo del formulario."""
    return (MovimientoInventario.objects.filter(sede=sede, tipo__in=TIPOS_AJUSTE)
            .select_related("producto", "usuario")[:cantidad])


# ---------------------------------------------------------------------------
# CUS23 Consultar movimientos (solo lectura)
# ---------------------------------------------------------------------------

def consultar_movimientos(usuario, texto="", sede=None, tipo="", desde=None, hasta=None):
    """Administrador: todas las sedes (puede filtrar una). Almacenero: siempre su sede (RN14)."""
    if desde and hasta and desde > hasta:
        raise DatosNoValidos("La fecha «desde» no puede ser posterior a la fecha «hasta».", campo="hasta")
    movimientos = MovimientoInventario.objects.select_related("producto", "sede", "usuario")
    if not usuario.ve_todas_las_sedes:
        movimientos = movimientos.filter(sede=usuario.sede)
    elif sede is not None:
        movimientos = movimientos.filter(sede=sede)
    texto = (texto or "").strip()
    if texto:
        movimientos = movimientos.filter(
            Q(producto__codigo__iexact=texto) | Q(producto__nombre__icontains=texto)
            | Q(documento_referencia__iexact=texto)
        )
    if tipo:
        if tipo not in TipoMovimiento.values:
            raise DatosNoValidos("Tipo de movimiento no válido.", campo="tipo")
        movimientos = movimientos.filter(tipo=tipo)
    if desde:
        movimientos = movimientos.filter(fecha_hora__date__gte=desde)
    if hasta:
        movimientos = movimientos.filter(fecha_hora__date__lte=hasta)
    return movimientos


def es_entrada(tipo):
    return tipo in TIPOS_ENTRADA


def obtener_producto_activo(pk):
    """Producto activo por su id, o None (para la pantalla de ajuste)."""
    try:
        return Producto.objects.select_related("categoria").filter(pk=int(pk), activo=True).first()
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# CUS14 Consultar alertas de stock mínimo
# ---------------------------------------------------------------------------

def cantidad_sugerida(stock, stock_minimo):
    """Cantidad que se propone pedir: lo necesario para llegar al doble del mínimo (al menos 1)."""
    return max(stock_minimo * 2 - stock, 1)


def alertas_stock_minimo(usuario, sede=None):
    """CUS14: productos activos con stock menor o igual a su mínimo (misma regla que CUS10).

    Almacenero: solo su sede. Encargado de Compras: todas, o la que elija. Cada alerta indica si ya
    hay una solicitud de reposición pendiente (para no pedir dos veces).
    """
    from compras.models import EstadoSolicitud, SolicitudReposicion  # import aquí: compras depende de inventario

    filas = (ProductoSede.objects.filter(producto__activo=True, sede__activo=True, stock__lte=F("producto__stock_minimo"))
             .select_related("producto", "producto__categoria", "sede").order_by("sede__nombre", "producto__nombre"))
    if not usuario.ve_todas_las_sedes:
        filas = filas.filter(sede=usuario.sede)
    elif sede is not None:
        filas = filas.filter(sede=sede)
    pendientes = {
        (s.producto_id, s.sede_id): s
        for s in SolicitudReposicion.objects.filter(estado=EstadoSolicitud.PENDIENTE)
    }
    return [{"producto": f.producto, "sede": f.sede, "stock": f.stock, "minimo": f.producto.stock_minimo,
             "faltante": f.producto.stock_minimo - f.stock, "sugerido": cantidad_sugerida(f.stock, f.producto.stock_minimo),
             "solicitud": pendientes.get((f.producto_id, f.sede_id))} for f in filas]
