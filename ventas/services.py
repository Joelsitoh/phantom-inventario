"""Servicios de ventas (capa de control): CUS12 Registrar venta, con CUS11 (verificar stock) y CUS13
(generar comprobante). Un control por operación, como el ejemplo del profesor (ML_S07 pág. 13):

    c_VerificarStock      → inventario.services.verificar_stock()      (al agregar un producto)
    c_BuscarCliente       → buscar_cliente()
    c_CalcularTotal       → calcular_total()
    c_RegistrarVenta      → registrar_venta()
    c_GenerarComprobante  → generar_comprobante()                      (CUS13)
    c_ActualizarStock     → inventario.services.actualizar_stock()     (lo llama c_RegistrarVenta)

Mientras el vendedor arma la venta, el detalle y el cliente viven en un «borrador» (un diccionario
simple que la vista guarda en la sesión del usuario). Nada se guarda en la base hasta confirmar.
"""

import re
from decimal import Decimal

from django.db import transaction

from catalogo.models import Producto
from core.errores import DatosNoValidos, StockInsuficiente
from inventario.models import ProductoSede, TipoMovimiento
from inventario.services import actualizar_stock, buscar_producto, verificar_stock

from .models import Cliente, ComprobanteVenta, DetalleComprobante, TipoDocumento

FORMATO_DOCUMENTO = {
    TipoDocumento.DNI: (r"^\d{8}$", "El DNI debe tener 8 dígitos."),
    TipoDocumento.RUC: (r"^\d{11}$", "El RUC debe tener 11 dígitos."),
    TipoDocumento.CE: (r"^[A-Za-z0-9]{9,12}$", "El carné de extranjería debe tener de 9 a 12 caracteres."),
}


# ---------------------------------------------------------------------------
# Borrador de la venta (en la sesión)
# ---------------------------------------------------------------------------

def borrador_vacio():
    return {"items": [], "cliente": {"tipo": TipoDocumento.DNI, "numero": "", "nombre": "", "existe": False}}


def _cantidad_en_borrador(borrador, producto_id):
    return next((i["cantidad"] for i in borrador["items"] if i["producto_id"] == producto_id), 0)


def productos_para_vender(texto, sede):
    """Paso 3–4: productos activos que coinciden con el código o el nombre, con su stock en la sede."""
    productos = list(buscar_producto(texto).order_by("nombre")[:15])
    stocks = dict(ProductoSede.objects.filter(sede=sede, producto__in=productos).values_list("producto_id", "stock"))
    return [{"producto": p, "stock": stocks.get(p.pk, 0)} for p in productos]


def agregar_al_borrador(borrador, producto, cantidad, sede):
    """Agrega (o suma) un producto al detalle si el stock alcanza (c_VerificarStock, CUS11).

    Flujo alterno 4.2: si no alcanza se lanza StockInsuficiente con el stock disponible y no se agrega.
    Si el producto ya está en el detalle, se verifica la SUMA (PLAN 7.2).
    """
    if producto is None or not producto.activo:
        raise DatosNoValidos("Producto no encontrado.", campo="texto")                  # flujo alterno 4.1
    if not isinstance(cantidad, int) or isinstance(cantidad, bool) or cantidad <= 0:
        raise DatosNoValidos("La cantidad debe ser un número entero mayor que cero.", campo="cantidad")
    ya_en_venta = _cantidad_en_borrador(borrador, producto.pk)
    disponible, alcanza = verificar_stock(producto, sede, ya_en_venta + cantidad)
    if not alcanza:
        extra = f" y ya hay {ya_en_venta} en esta venta" if ya_en_venta else ""
        raise StockInsuficiente(
            f"Stock insuficiente de «{producto.nombre}»: hay {disponible} en {sede}{extra}.", campo="cantidad")
    for item in borrador["items"]:
        if item["producto_id"] == producto.pk:
            item["cantidad"] += cantidad
            break
    else:
        borrador["items"].append({"producto_id": producto.pk, "cantidad": cantidad})
    return borrador


def quitar_del_borrador(borrador, producto_id):
    """Flujo alterno 5.1: quita el producto del detalle (el total se recalcula al mostrarlo)."""
    borrador["items"] = [i for i in borrador["items"] if i["producto_id"] != producto_id]
    return borrador


def detalle_del_borrador(borrador):
    """Detalle listo para mostrar: producto, precio actual, cantidad y subtotal.

    Devuelve (detalle, retirados): si un producto se desactivó mientras se armaba la venta,
    sale del detalle y se informa su nombre.
    """
    ids = [i["producto_id"] for i in borrador["items"]]
    productos = {p.pk: p for p in Producto.objects.filter(pk__in=ids)}
    detalle, retirados = [], []
    for item in borrador["items"]:
        producto = productos.get(item["producto_id"])
        if producto is None or not producto.activo:
            retirados.append(producto.nombre if producto else "un producto")
            continue
        detalle.append({"producto": producto, "cantidad": item["cantidad"], "precio_unitario": producto.precio_venta,
                        "subtotal": producto.precio_venta * item["cantidad"]})
    if retirados:
        borrador["items"] = [i for i in borrador["items"] if i["producto_id"] in
                             {d["producto"].pk for d in detalle}]
    return detalle, retirados


def calcular_total(detalle):
    """c_CalcularTotal: suma de subtotales. Sin IGV: la facturación SUNAT está fuera del alcance."""
    return sum((linea["subtotal"] for linea in detalle), Decimal("0.00"))


# ---------------------------------------------------------------------------
# Cliente
# ---------------------------------------------------------------------------

def validar_documento(tipo, numero):
    numero = (numero or "").strip().upper()
    if tipo not in FORMATO_DOCUMENTO:
        raise DatosNoValidos("Seleccione el tipo de documento del cliente.", campo="tipo_documento")
    if not numero:
        raise DatosNoValidos("Ingrese el número de documento del cliente.", campo="numero_documento")  # 6.1
    patron, mensaje = FORMATO_DOCUMENTO[tipo]
    if not re.match(patron, numero):
        raise DatosNoValidos(mensaje, campo="numero_documento")
    return numero


def buscar_cliente(tipo, numero):
    """c_BuscarCliente: devuelve el cliente registrado con ese documento, o None si es nuevo."""
    numero = validar_documento(tipo, numero)
    return Cliente.objects.filter(tipo_documento=tipo, numero_documento=numero).first()


def guardar_cliente_en_borrador(borrador, tipo, numero, nombre=""):
    """Operación «Buscar cliente»: si existe se llena su nombre; si no, el vendedor lo escribe."""
    cliente = buscar_cliente(tipo, numero)
    borrador["cliente"] = {"tipo": tipo, "numero": validar_documento(tipo, numero),
                           "nombre": cliente.nombre if cliente else (nombre or "").strip(),
                           "existe": cliente is not None}
    return cliente


# ---------------------------------------------------------------------------
# Confirmar la venta
# ---------------------------------------------------------------------------

def recordar_cliente_escrito(borrador, tipo, numero, nombre):
    """Guarda lo que el vendedor ya escribió del cliente (sin validarlo todavía) para que no se borre
    al agregar o quitar productos. Se valida al buscar el cliente o al confirmar la venta."""
    actual = borrador["cliente"]
    numero = (numero or "").strip().upper()
    tipo = tipo if tipo in FORMATO_DOCUMENTO else actual["tipo"]
    mismo = actual.get("existe") and actual["tipo"] == tipo and actual["numero"] == numero
    borrador["cliente"] = {"tipo": tipo, "numero": numero, "existe": bool(mismo),
                           "nombre": actual["nombre"] if mismo else (nombre or "").strip()[:150]}


def generar_comprobante(comprobante):
    """c_GenerarComprobante (CUS13): asigna el número correlativo CV-000001 y devuelve el comprobante."""
    comprobante.asignar_numero()
    return comprobante


def registrar_venta(vendedor, datos_cliente, items):
    """c_RegistrarVenta (CUS12 paso 6–7). Todo o nada (RNF08).

    `items` = [{"producto_id", "cantidad"}] del borrador. Valida (flujo alterno 6.1), registra al
    cliente si es nuevo, guarda el comprobante con su detalle, genera el número (CUS13) y descuenta
    el stock de cada producto con c_ActualizarStock, que VUELVE a verificar el stock con la fila
    bloqueada: si otro vendedor se llevó las unidades, se rechaza todo (StockInsuficiente).
    """
    sede = getattr(vendedor, "sede", None)
    if sede is None:
        raise DatosNoValidos("Solo un vendedor con sede asignada puede registrar ventas.")
    if not items:
        raise DatosNoValidos("La venta no tiene productos. Agregue al menos uno.")              # 6.1
    tipo = datos_cliente.get("tipo")
    numero = validar_documento(tipo, datos_cliente.get("numero"))                                 # 6.1
    nombre = (datos_cliente.get("nombre") or "").strip()

    with transaction.atomic():
        cliente = Cliente.objects.filter(tipo_documento=tipo, numero_documento=numero).first()
        if cliente is None:                                    # registra al cliente si es nuevo
            if not nombre:
                raise DatosNoValidos("Ingrese el nombre del cliente nuevo.", campo="nombre")      # 6.1
            cliente = Cliente.objects.create(tipo_documento=tipo, numero_documento=numero, nombre=nombre)

        productos = {p.pk: p for p in Producto.objects.filter(pk__in=[i["producto_id"] for i in items])}
        detalle = []
        for item in items:
            producto = productos.get(item["producto_id"])
            if producto is None or not producto.activo:
                raise DatosNoValidos("Uno de los productos ya no está disponible. Quítelo de la venta.")
            cantidad = item["cantidad"]
            if not isinstance(cantidad, int) or cantidad <= 0:
                raise DatosNoValidos("Hay una cantidad no válida en el detalle.")
            detalle.append({"producto": producto, "cantidad": cantidad, "precio_unitario": producto.precio_venta,
                            "subtotal": producto.precio_venta * cantidad})

        comprobante = ComprobanteVenta.objects.create(cliente=cliente, vendedor=vendedor, sede=sede,
                                                      total=calcular_total(detalle))
        DetalleComprobante.objects.bulk_create([
            DetalleComprobante(comprobante=comprobante, producto=l["producto"], cantidad=l["cantidad"],
                               precio_unitario=l["precio_unitario"], subtotal=l["subtotal"]) for l in detalle
        ])
        generar_comprobante(comprobante)   # el número va antes del stock: cada movimiento lo lleva como referencia
        for linea in detalle:
            actualizar_stock(linea["producto"], sede, linea["cantidad"], TipoMovimiento.SALIDA_VENTA,
                             vendedor, comprobante.numero)
    return comprobante


def obtener_comprobante(pk, usuario):
    """El vendedor ve los comprobantes de su sede (RN14). None si no existe o es de otra sede."""
    try:
        return (ComprobanteVenta.objects.select_related("cliente", "vendedor", "sede")
                .prefetch_related("detalles__producto").filter(pk=int(pk), sede=usuario.sede).first())
    except (TypeError, ValueError):
        return None
