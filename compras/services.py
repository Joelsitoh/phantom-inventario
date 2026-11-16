"""Servicios de compras (capa de control).

CUS09 Proveedores · CUS15 Solicitud de reposición · CUS16 Generar orden de compra
(c_GenerarOrden, c_CalcularTotal) · CUS17 Consultar órdenes · CUS18 Anular orden.
CUS19 Registrar recepción de mercadería (c_RegistrarRecepcion).
"""

from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import F, Q

from catalogo.models import Producto
from core.errores import DatosNoValidos, ErrorDeNegocio
from core.models import Sede
from core.services import filtrar_por_estado
from core.validaciones import MONTO_MAXIMO, validar_cantidad, validar_total

from .models import (
    DetalleNotaRecepcion, DetalleOrdenCompra, EstadoOrden, EstadoSolicitud, NotaRecepcion, OrdenCompra, Proveedor,
    SolicitudReposicion,
)


def listar_proveedores(texto="", estado="todos"):
    proveedores = Proveedor.objects.all()
    if texto:
        proveedores = proveedores.filter(Q(ruc__unaccent__icontains=texto) | Q(razon_social__unaccent__icontains=texto)
                                         | Q(contacto__unaccent__icontains=texto))
    return filtrar_por_estado(proveedores, estado)


def _datos_limpios(datos):
    razon = (datos.get("razon_social") or "").strip()
    if not razon:
        raise DatosNoValidos("Ingrese la razón social.", campo="razon_social")
    correo = (datos.get("correo") or "").strip()
    if correo:
        try:
            validate_email(correo)
        except ValidationError:
            raise DatosNoValidos("Ingrese un correo válido.", campo="correo")
    telefono = (datos.get("telefono") or "").strip()
    if telefono and not all(c.isdigit() or c in " +-()" for c in telefono):
        raise DatosNoValidos("El teléfono solo puede tener números y los signos + - ( ).", campo="telefono")
    return {"razon_social": razon, "direccion": (datos.get("direccion") or "").strip(), "telefono": telefono,
            "correo": correo, "contacto": (datos.get("contacto") or "").strip()}


def registrar_proveedor(datos, usuario):
    ruc = (datos.get("ruc") or "").strip()
    if not (len(ruc) == 11 and ruc.isdigit()):
        raise DatosNoValidos("El RUC debe tener 11 dígitos.", campo="ruc")
    limpios = _datos_limpios(datos)
    if Proveedor.objects.filter(ruc=ruc).exists():
        raise DatosNoValidos("Ya existe un proveedor con ese RUC.", campo="ruc")
    try:
        with transaction.atomic():
            return Proveedor.objects.create(ruc=ruc, activo=True, **limpios)
    except IntegrityError:
        raise DatosNoValidos("Ya existe un proveedor con ese RUC.", campo="ruc")


def modificar_proveedor(proveedor, datos, usuario):
    """El RUC no se cambia (identifica al proveedor en sus órdenes de compra)."""
    for campo, valor in _datos_limpios(datos).items():
        setattr(proveedor, campo, valor)
    proveedor.save()
    return proveedor


def cambiar_estado_proveedor(proveedor, activo, usuario):
    """Un proveedor inactivo no aparece al generar órdenes de compra (CUS16); sus órdenes quedan."""
    proveedor.activo = activo
    proveedor.save(update_fields=["activo"])
    return proveedor


# ---------------------------------------------------------------------------
# CUS15 Registrar solicitud de reposición (Almacenero, su sede)
# ---------------------------------------------------------------------------

def listar_solicitudes(usuario, estado=""):
    """Solicitudes de la sede del almacenero (Compras las ve todas)."""
    solicitudes = SolicitudReposicion.objects.select_related("producto", "sede", "solicitante", "orden_compra")
    if not usuario.ve_todas_las_sedes:
        solicitudes = solicitudes.filter(sede=usuario.sede)
    if estado in EstadoSolicitud.values:
        solicitudes = solicitudes.filter(estado=estado)
    return solicitudes


def solicitud_pendiente(producto, sede):
    return SolicitudReposicion.objects.filter(producto=producto, sede=sede, estado=EstadoSolicitud.PENDIENTE).first()


ESTADOS_EN_CURSO = (EstadoOrden.EMITIDA, EstadoOrden.RECIBIDA_PARCIALMENTE)


def en_camino():
    """Lo que todavía traen las órdenes en curso (Emitida o Recibida parcialmente), por producto y sede:
    {(producto_id, sede_id): {"cantidad": unidades que faltan llegar, "ordenes": ["OC-…", …]}}.

    Como en los sistemas de inventario reales, para decidir si hay que reponer se mira el stock del
    estante MÁS lo que ya viene en camino (posición de inventario).
    """
    detalles = (DetalleOrdenCompra.objects.filter(orden__estado__in=ESTADOS_EN_CURSO, cantidad_recibida__lt=F("cantidad"))
                .select_related("orden").order_by("orden__numero"))
    camino = {}
    for d in detalles:
        e = camino.setdefault((d.producto_id, d.orden.sede_destino_id), {"cantidad": 0, "ordenes": []})
        e["cantidad"] += d.cantidad - d.cantidad_recibida
        if d.orden.numero not in e["ordenes"]:
            e["ordenes"].append(d.orden.numero)
    return camino


def en_camino_de(producto, sede):
    return en_camino().get((producto.pk, sede.pk), {"cantidad": 0, "ordenes": []})


def registrar_solicitud(almacenero, producto, cantidad):
    """CUS15: queda «Pendiente» con número SR-…. Reglas: una sola solicitud pendiente por producto y sede,
    y no se pide si lo que ya viene en órdenes de compra en curso alcanza para superar el mínimo (RN17)."""
    sede = getattr(almacenero, "sede", None)
    if sede is None:
        raise DatosNoValidos("Solo un almacenero con sede asignada puede registrar solicitudes.")
    if producto is None or not producto.activo:
        raise DatosNoValidos("Seleccione un producto activo.", campo="producto")
    validar_cantidad(cantidad)
    with transaction.atomic():
        existente = solicitud_pendiente(producto, sede)
        if existente:
            raise DatosNoValidos(f"Ya hay una solicitud pendiente de «{producto.nombre}» en {sede}: {existente.numero}.",
                                 campo="cantidad")
        viene = en_camino_de(producto, sede)
        if viene["cantidad"]:
            from inventario.services import stock_en_sede
            stock = stock_en_sede(producto, sede)
            if stock + viene["cantidad"] > producto.stock_minimo:      # lo que viene ya alcanza el mínimo
                ordenes = ", ".join(viene["ordenes"])
                raise DatosNoValidos(
                    f"«{producto.nombre}» ya viene en la orden de compra {ordenes} ({viene['cantidad']} unid.) y con eso "
                    f"supera su stock mínimo ({producto.stock_minimo}). Regístrelo en «Recepción de mercadería» cuando llegue.",
                    campo="cantidad")
        solicitud = SolicitudReposicion.objects.create(sede=sede, producto=producto, cantidad_solicitada=cantidad,
                                                       solicitante=almacenero, estado=EstadoSolicitud.PENDIENTE)
        solicitud.asignar_numero()
    return solicitud


# ---------------------------------------------------------------------------
# CUS16 Generar orden de compra (c_GenerarOrden, c_CalcularTotal) con borrador en la sesión
# ---------------------------------------------------------------------------

def borrador_orden_vacio():
    return {"proveedor_id": None, "sede_id": None, "items": []}


def obtener_solicitudes_pendientes(sede):
    """c_GenerarOrden, pasos 3 y 4: solicitudes pendientes de la sede de destino (flujo alterno 4.1 si no hay)."""
    if sede is None:
        return SolicitudReposicion.objects.none()
    return (SolicitudReposicion.objects.filter(sede=sede, estado=EstadoSolicitud.PENDIENTE, producto__activo=True)
            .select_related("producto", "solicitante").order_by("fecha"))


def _costo(valor, campo="costo"):
    try:
        costo = Decimal(str(valor).strip()).quantize(Decimal("0.01"))
        if not costo.is_finite():       # «nan» o «infinity» no son números
            raise InvalidOperation
    except (InvalidOperation, TypeError, ValueError):
        raise DatosNoValidos("Ingrese un costo unitario válido.", campo=campo)
    if costo <= 0:
        raise DatosNoValidos("El costo unitario debe ser mayor que 0.", campo=campo)    # flujo alterno 8.1
    if costo > MONTO_MAXIMO:
        raise DatosNoValidos("El costo unitario no puede ser mayor que S/ 99,999.99.", campo=campo)
    return costo


def _sumar_item(borrador, producto, cantidad, costo, solicitud_id=None):
    """Si el producto ya está en el detalle, se suma en una sola línea (PLAN 7.3)."""
    for item in borrador["items"]:
        if item["producto_id"] == producto.pk:
            item["cantidad"] += cantidad
            if solicitud_id and solicitud_id not in item["solicitudes"]:
                item["solicitudes"].append(solicitud_id)
            return
    borrador["items"].append({"producto_id": producto.pk, "cantidad": cantidad, "costo": str(costo),
                              "solicitudes": [solicitud_id] if solicitud_id else []})


def elegir_proveedor_y_sede(borrador, proveedor, sede):
    """Paso 2: proveedor y sede de destino. Si cambia la sede, las solicitudes de la otra sede se desenlazan."""
    if proveedor is None or not proveedor.activo:
        raise DatosNoValidos("Seleccione un proveedor activo.", campo="proveedor")
    if sede is None or not sede.activo:
        raise DatosNoValidos("Seleccione una sede de destino activa.", campo="sede")
    cambio_sede = borrador["sede_id"] not in (None, sede.pk)
    borrador["proveedor_id"], borrador["sede_id"] = proveedor.pk, sede.pk
    if cambio_sede:
        for item in borrador["items"]:
            item["solicitudes"] = []
    return cambio_sede


def agregar_solicitudes(borrador, ids):
    """«Agregar seleccionadas»: cantidad = la solicitada; costo = el costo del producto (ambos editables)."""
    if not ids:
        raise DatosNoValidos("Marque al menos una solicitud.")
    ya = {s for item in borrador["items"] for s in item["solicitudes"]}
    sede = Sede.objects.filter(pk=borrador["sede_id"]).first()
    agregadas = 0
    for solicitud in obtener_solicitudes_pendientes(sede).filter(pk__in=ids):
        if solicitud.pk in ya:
            continue
        costo = solicitud.producto.costo if solicitud.producto.costo > 0 else Decimal("0.01")
        _sumar_item(borrador, solicitud.producto, solicitud.cantidad_solicitada, costo, solicitud.pk)
        agregadas += 1
    return agregadas


def agregar_producto_directo(borrador, producto, cantidad, costo):
    """Bloque «Agregar producto directo» (también cuando no hay solicitudes, flujo alterno 4.1)."""
    if producto is None or not producto.activo:
        raise DatosNoValidos("Producto no encontrado.", campo="texto")
    validar_cantidad(cantidad)  # 8.1
    _sumar_item(borrador, producto, cantidad, _costo(costo))


def quitar_de_orden(borrador, producto_id):
    """«Quitar»: la línea sale del detalle y sus solicitudes quedan libres (siguen pendientes)."""
    borrador["items"] = [i for i in borrador["items"] if i["producto_id"] != producto_id]


def actualizar_cantidades(borrador, cambios):
    """Cantidad y costo de cada línea son editables. `cambios` = {producto_id: (cantidad, costo)}."""
    for item in borrador["items"]:
        if item["producto_id"] in cambios:
            cantidad, costo = cambios[item["producto_id"]]
            try:
                cantidad = int(cantidad)
            except (TypeError, ValueError):
                raise DatosNoValidos("Las cantidades deben ser números enteros mayores que cero.")
            if cantidad <= 0:
                raise DatosNoValidos("Las cantidades deben ser números enteros mayores que cero.")   # 8.1
            validar_cantidad(cantidad)
            item["cantidad"], item["costo"] = cantidad, str(_costo(costo))


def detalle_de_orden(borrador):
    productos = {p.pk: p for p in Producto.objects.filter(pk__in=[i["producto_id"] for i in borrador["items"]])}
    detalle = []
    for item in borrador["items"]:
        producto = productos.get(item["producto_id"])
        if producto is None:
            continue
        costo = Decimal(item["costo"])
        detalle.append({"producto": producto, "cantidad": item["cantidad"], "costo_unitario": costo,
                        "subtotal": costo * item["cantidad"], "solicitudes": item["solicitudes"]})
    return detalle


def calcular_total(detalle):
    """c_CalcularTotal (CUS16): suma de cantidad por costo unitario."""
    return sum((linea["subtotal"] for linea in detalle), Decimal("0.00"))


def generar_orden(encargado, proveedor, sede, items):
    """c_GenerarOrden (CUS16 pasos 8 y 9). Todo o nada (RNF08).

    Valida (flujo alterno 8.1), guarda la orden «Emitida» con número OC-…, su detalle, y cambia
    las solicitudes incluidas a «Atendida» enlazándolas a la orden.
    """
    if proveedor is None or not proveedor.activo:
        raise DatosNoValidos("Seleccione un proveedor activo.", campo="proveedor")
    if sede is None or not sede.activo:
        raise DatosNoValidos("Seleccione una sede de destino activa.", campo="sede")
    if not items:
        raise DatosNoValidos("La orden no tiene productos. Agregue solicitudes o productos.")        # 8.1
    with transaction.atomic():
        productos = {p.pk: p for p in Producto.objects.filter(pk__in=[i["producto_id"] for i in items])}
        lineas, ids_solicitudes = [], []
        for item in items:
            producto = productos.get(item["producto_id"])
            if producto is None or not producto.activo:
                raise DatosNoValidos("Uno de los productos ya no está activo. Quítelo de la orden.")
            cantidad, costo = item["cantidad"], _costo(item["costo"])
            if not isinstance(cantidad, int) or cantidad <= 0:
                raise DatosNoValidos("Las cantidades deben ser números enteros mayores que cero.")   # 8.1
            lineas.append({"producto": producto, "cantidad": cantidad, "costo_unitario": costo,
                           "subtotal": costo * cantidad})
            ids_solicitudes += item.get("solicitudes", [])

        solicitudes = list(SolicitudReposicion.objects.select_for_update().filter(pk__in=ids_solicitudes))
        for solicitud in solicitudes:
            if solicitud.estado != EstadoSolicitud.PENDIENTE or solicitud.sede_id != sede.pk:
                raise DatosNoValidos(f"La solicitud {solicitud.numero} ya no está pendiente para {sede}. "
                                     "Quítela de la orden.")

        orden = OrdenCompra.objects.create(proveedor=proveedor, sede_destino=sede, encargado=encargado,
                                           total=validar_total(calcular_total(lineas)), estado=EstadoOrden.EMITIDA)
        DetalleOrdenCompra.objects.bulk_create([
            DetalleOrdenCompra(orden=orden, producto=l["producto"], cantidad=l["cantidad"],
                               costo_unitario=l["costo_unitario"], subtotal=l["subtotal"]) for l in lineas
        ])
        orden.asignar_numero()
        for solicitud in solicitudes:
            solicitud.estado, solicitud.orden_compra = EstadoSolicitud.ATENDIDA, orden
            solicitud.save(update_fields=["estado", "orden_compra"])
    return orden


# ---------------------------------------------------------------------------
# CUS17 Consultar órdenes · CUS18 Anular orden
# ---------------------------------------------------------------------------

def listar_ordenes(texto="", estado="", proveedor=None, sede=None):
    ordenes = OrdenCompra.objects.select_related("proveedor", "sede_destino", "encargado")
    if texto:
        ordenes = ordenes.filter(Q(numero__unaccent__icontains=texto) | Q(proveedor__razon_social__unaccent__icontains=texto))
    if estado in EstadoOrden.values:
        ordenes = ordenes.filter(estado=estado)
    if proveedor is not None:
        ordenes = ordenes.filter(proveedor=proveedor)
    if sede is not None:
        ordenes = ordenes.filter(sede_destino=sede)
    return ordenes


def obtener_orden(pk):
    try:
        return (OrdenCompra.objects.select_related("proveedor", "sede_destino", "encargado")
                .prefetch_related("detalles__producto", "solicitudes", "notas_recepcion").filter(pk=int(pk)).first())
    except (TypeError, ValueError):
        return None


def se_puede_anular(orden):
    """CUS18: solo si está «Emitida» y no tiene recepciones."""
    return orden.estado == EstadoOrden.EMITIDA and not orden.notas_recepcion.exists()


def anular_orden(encargado, orden):
    """CUS18: la orden pasa a «Anulada» y sus solicitudes vuelven a «Pendiente» (PLAN 8 y 12.6)."""
    with transaction.atomic():
        orden = OrdenCompra.objects.select_for_update().get(pk=orden.pk)
        if not se_puede_anular(orden):
            raise ErrorDeNegocio(f"La orden {orden.numero} no se puede anular: solo se anulan órdenes «Emitidas» "
                                 "sin recepciones.")
        orden.estado = EstadoOrden.ANULADA
        orden.save(update_fields=["estado"])
        SolicitudReposicion.objects.filter(orden_compra=orden).update(estado=EstadoSolicitud.PENDIENTE, orden_compra=None)
    return orden


# ---------------------------------------------------------------------------
# CUS19 Registrar recepción de mercadería (c_RegistrarRecepcion) — Almacenero de la sede de destino
# ---------------------------------------------------------------------------

ESTADOS_POR_RECIBIR = [EstadoOrden.EMITIDA, EstadoOrden.RECIBIDA_PARCIALMENTE]


def obtener_ordenes_pendientes(sede):
    """Paso 2: órdenes «Emitidas» o «Recibidas parcialmente» con destino a la sede (alterno 2.1 si no hay)."""
    return (OrdenCompra.objects.filter(sede_destino=sede, estado__in=ESTADOS_POR_RECIBIR)
            .select_related("proveedor").order_by("fecha"))


def obtener_detalle_orden(pk, sede):
    """Pasos 3–4: la orden elegida (solo si es de la sede y sigue pendiente) con lo pedido, recibido y pendiente."""
    try:
        orden = obtener_ordenes_pendientes(sede).filter(pk=int(pk)).first()
    except (TypeError, ValueError):
        return None, []
    if orden is None:
        return None, []
    detalle = list(orden.detalles.select_related("producto").order_by("producto__nombre"))
    return orden, detalle


def ultimas_recepciones(sede, cantidad=5):
    return (NotaRecepcion.objects.filter(orden_compra__sede_destino=sede)
            .select_related("orden_compra__proveedor", "almacenero").order_by("-fecha", "-id")[:cantidad])


def _entero_no_negativo(valor, nombre_producto, campo):
    if valor in (None, ""):
        return 0
    try:
        numero = int(str(valor).strip())
    except (TypeError, ValueError):
        raise DatosNoValidos(f"«{nombre_producto}»: ingrese un número entero.", campo=campo)
    if numero < 0:
        raise DatosNoValidos(f"«{nombre_producto}»: la cantidad no puede ser negativa.", campo=campo)
    return numero


def registrar_recepcion(almacenero, orden, cantidades, guia_remision, observaciones=""):
    """c_RegistrarRecepcion (CUS19 pasos 5–8). Todo o nada (RNF08).

    `cantidades` = {id del detalle de la orden: cantidad recibida (texto o número)}.
    Valida (alterno 6.1: alguna supera lo pendiente, todas son cero o falta la guía), guarda la
    nota NR-… solo con los productos recibidos, suma lo recibido a la orden, llama a c_ActualizarStock
    (entrada por compra) y cambia el estado de la orden: «Recibida» si ya no falta nada o
    «Recibida parcialmente» si aún falta algo (alterno 7.1).
    """
    from inventario.models import TipoMovimiento
    from inventario.services import actualizar_stock

    sede = getattr(almacenero, "sede", None)
    if sede is None:
        raise DatosNoValidos("Solo un almacenero con sede asignada puede registrar recepciones.")
    guia = (guia_remision or "").strip()
    if not guia:
        raise DatosNoValidos("Ingrese el número de guía de remisión.", campo="guia_remision")       # 6.1

    with transaction.atomic():
        orden = OrdenCompra.objects.select_for_update().filter(pk=orden.pk).first()
        if orden is None or orden.sede_destino_id != sede.pk or orden.estado not in ESTADOS_POR_RECIBIR:
            raise DatosNoValidos("Esa orden ya no está pendiente de recepción en su sede.")
        detalles = list(orden.detalles.select_for_update().select_related("producto"))
        recibido = {}
        for d in detalles:
            campo = f"cantidad_{d.pk}"
            cantidad = _entero_no_negativo(cantidades.get(d.pk, cantidades.get(str(d.pk))), d.producto.nombre, campo)
            if cantidad > d.pendiente:                                                                 # 6.1
                raise DatosNoValidos(f"«{d.producto.nombre}»: se ingresaron {cantidad} pero solo faltan {d.pendiente}.",
                                     campo=campo)
            if cantidad:
                recibido[d.pk] = cantidad
        if not recibido:                                                                               # 6.1
            raise DatosNoValidos("Ingrese la cantidad recibida de al menos un producto.")

        nota = NotaRecepcion.objects.create(orden_compra=orden, guia_remision=guia,
                                            observaciones=(observaciones or "").strip(), almacenero=almacenero)
        nota.asignar_numero()
        for d in detalles:
            cantidad = recibido.get(d.pk)
            if not cantidad:
                continue
            DetalleNotaRecepcion.objects.create(nota=nota, producto=d.producto, cantidad_recibida=cantidad)
            d.cantidad_recibida += cantidad
            d.save(update_fields=["cantidad_recibida"])
            actualizar_stock(d.producto, sede, cantidad, TipoMovimiento.ENTRADA_COMPRA, almacenero, nota.numero)

        completa = all(d.pendiente == 0 for d in detalles)
        orden.estado = EstadoOrden.RECIBIDA if completa else EstadoOrden.RECIBIDA_PARCIALMENTE        # 7.1
        orden.save(update_fields=["estado"])
    return nota
