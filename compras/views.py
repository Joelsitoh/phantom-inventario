"""Vistas de compras: CUS09, CUS15, CUS16 (i_GenerarOrden), CUS17 y CUS18.

Solo reciben la petición, guardan el borrador de la orden en la sesión, llaman al servicio y
muestran la pantalla. Cada botón de i_GenerarOrden es una operación con su propia dirección.
"""

from django.contrib import messages
from django.core.paginator import Paginator
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.errores import ErrorDeNegocio
from core.mantenimiento import Columna, Mantenimiento, vista_cambiar_estado, vista_formulario, vista_lista
from core.models import Sede
from core.permisos import ALMACENERO, COMPRAS, rol_requerido
from inventario.forms import FormularioBuscarProducto
from inventario.services import buscar_producto, obtener_producto_activo, stock_en_sede

from . import services
from .forms import (
    FormularioEncabezadoOrden, FormularioFiltroOrdenes, FormularioProductoOrden, FormularioProveedor,
    FormularioRecepcion, FormularioSolicitud,
)
from .models import EstadoSolicitud, Proveedor

PROVEEDORES = Mantenimiento(
    titulo="Proveedores", singular="proveedor", femenino=False, caso="CUS09",
    descripcion="Empresas a las que se compra mercadería. Un proveedor inactivo no aparece al generar órdenes de compra.",
    urls={"lista": "compras:proveedores", "nuevo": "compras:proveedor_nuevo",
          "modificar": "compras:proveedor_modificar", "estado": "compras:proveedor_estado"},
    formulario_registro=FormularioProveedor, formulario_modificacion=FormularioProveedor,
    titulo_registro="Nuevo proveedor", titulo_modificacion="Modificar proveedor",
    columnas=[Columna("RUC", lambda p: p.ruc, "celda-codigo"),
              Columna("Razón social", lambda p: p.razon_social, "celda-principal"),
              Columna("Contacto", lambda p: p.contacto or "Sin contacto"),
              Columna("Teléfono", lambda p: p.telefono or "Sin teléfono", "texto-tenue")],
    listar=services.listar_proveedores, registrar=services.registrar_proveedor,
    modificar=services.modificar_proveedor, cambiar_estado=services.cambiar_estado_proveedor,
    texto_busqueda="RUC, razón social o contacto",
)

CLAVE_ORDEN = "orden_borrador"


# --- CUS09 Gestionar proveedores ---
@rol_requerido(COMPRAS)
def proveedores(request):
    return vista_lista(request, PROVEEDORES)


@rol_requerido(COMPRAS)
def proveedor_nuevo(request):
    return vista_formulario(request, PROVEEDORES)


@rol_requerido(COMPRAS)
def proveedor_modificar(request, pk):
    return vista_formulario(request, PROVEEDORES, get_object_or_404(Proveedor, pk=pk))


@rol_requerido(COMPRAS)
@require_POST
def proveedor_estado(request, pk):
    return vista_cambiar_estado(request, PROVEEDORES, get_object_or_404(Proveedor, pk=pk))


# --- CUS15 Registrar solicitud de reposición ---
@rol_requerido(ALMACENERO)
def solicitudes(request):
    """Lista las solicitudes de la sede y registra nuevas (producto → cantidad → «Registrar solicitud»)."""
    sede = request.user.sede
    url = reverse("compras:solicitudes")
    busqueda = FormularioBuscarProducto(request.GET if "texto" in request.GET else None)
    producto, coincidencias, no_encontrado = None, [], False
    elegido = request.POST.get("producto") or request.GET.get("producto")
    if elegido:
        producto = obtener_producto_activo(elegido)
    elif busqueda.is_bound and busqueda.is_valid():
        coincidencias = list(buscar_producto(busqueda.cleaned_data["texto"])[:20])
        if len(coincidencias) == 1:
            producto, coincidencias = coincidencias[0], []
        no_encontrado = not producto and not coincidencias

    inicial = {"cantidad": request.GET.get("cantidad")} if request.GET.get("cantidad") else None
    formulario = FormularioSolicitud(request.POST or None, initial=inicial)
    if request.method == "POST":
        if producto is None:
            messages.error(request, "Seleccione un producto activo.")
            return redirect(url)
        if formulario.is_valid():
            try:
                solicitud = services.registrar_solicitud(request.user, producto, formulario.cleaned_data["cantidad"])
            except ErrorDeNegocio as error:
                formulario.add_error(error.campo if error.campo in formulario.fields else None, error.mensaje)
            else:
                messages.success(request, f"Solicitud {solicitud.numero} registrada: {producto.nombre} x"
                                          f"{solicitud.cantidad_solicitada}. Queda pendiente para Compras.")
                return redirect(url)

    estado = request.GET.get("estado", "")
    lista = Paginator(services.listar_solicitudes(request.user, estado), 25).get_page(request.GET.get("pagina"))
    return render(request, "compras/solicitudes.html", {
        "sede": sede, "busqueda": busqueda, "producto": producto, "coincidencias": coincidencias,
        "no_encontrado": no_encontrado, "formulario": formulario, "lista": lista, "estado": estado,
        "estados": EstadoSolicitud.choices, "stock_actual": stock_en_sede(producto, sede) if producto else None,
        "pendiente": services.solicitud_pendiente(producto, sede) if producto else None,
    })


# --- CUS17 Consultar órdenes de compra (i_ListadoOrdenes) ---
@rol_requerido(COMPRAS)
def ordenes(request):
    filtro = FormularioFiltroOrdenes(request.GET or None)
    datos = filtro.cleaned_data if filtro.is_bound and filtro.is_valid() else {}
    consulta = services.listar_ordenes(datos.get("texto", ""), datos.get("estado", ""),
                                       datos.get("proveedor"), datos.get("sede"))
    pagina = Paginator(consulta, 25).get_page(request.GET.get("pagina"))
    parametros = request.GET.copy()
    parametros.pop("pagina", None)
    return render(request, "compras/ordenes.html", {
        "filtro": filtro, "pagina": pagina, "hay_filtros": any(datos.values()) if datos else False,
        "parametros": parametros.urlencode(),
        "filas": [{"o": o, "anulable": services.se_puede_anular(o)} for o in pagina],
    })


@rol_requerido(COMPRAS)
def orden_detalle(request, pk):
    """«Ver» orden (CUS17) y pantalla final de CUS16, con Imprimir y Descargar PDF."""
    orden = services.obtener_orden(pk)
    if orden is None:
        raise Http404("Orden no encontrada")
    return render(request, "compras/orden_detalle.html", {"o": orden, "anulable": services.se_puede_anular(orden)})


@rol_requerido(COMPRAS)
def orden_pdf(request, pk):
    from xhtml2pdf import pisa

    orden = services.obtener_orden(pk)
    if orden is None:
        raise Http404("Orden no encontrada")
    respuesta = HttpResponse(content_type="application/pdf")
    respuesta["Content-Disposition"] = f'attachment; filename="{orden.numero}.pdf"'
    if pisa.CreatePDF(render_to_string("compras/orden_pdf.html", {"o": orden}), dest=respuesta, encoding="utf-8").err:
        raise Http404("No se pudo generar el PDF")
    return respuesta


# --- CUS18 Anular orden de compra (con confirmación) ---
@rol_requerido(COMPRAS)
def orden_anular(request, pk):
    orden = services.obtener_orden(pk)
    if orden is None:
        raise Http404("Orden no encontrada")
    if request.method == "POST":
        try:
            services.anular_orden(request.user, orden)
        except ErrorDeNegocio as error:
            messages.error(request, error.mensaje)
        else:
            messages.success(request, f"Orden {orden.numero} anulada. Sus solicitudes volvieron a «Pendiente».")
        return redirect("compras:orden_detalle", pk=orden.pk)
    return render(request, "compras/orden_anular.html", {"o": orden, "anulable": services.se_puede_anular(orden)})


# --- CUS16 Generar orden de compra (i_GenerarOrden) ---
def _borrador(request):
    return request.session.get(CLAVE_ORDEN) or services.borrador_orden_vacio()


def _guardar(request, borrador):
    request.session[CLAVE_ORDEN] = borrador
    request.session.modified = True


def _pantalla_orden(request, borrador, encabezado=None, form_producto=None, coincidencias=None, error=None):
    proveedor = Proveedor.objects.filter(pk=borrador["proveedor_id"]).first()
    sede = Sede.objects.filter(pk=borrador["sede_id"]).first()
    detalle = services.detalle_de_orden(borrador)
    en_orden = {s for item in borrador["items"] for s in item["solicitudes"]}
    return render(request, "compras/generar_orden.html", {
        "encabezado": encabezado or FormularioEncabezadoOrden(initial={"proveedor": proveedor, "sede": sede}),
        "form_producto": form_producto or FormularioProductoOrden(initial={"cantidad": 1}),
        "proveedor": proveedor, "sede": sede, "coincidencias": coincidencias or [], "error": error,
        "solicitudes": services.obtener_solicitudes_pendientes(sede) if sede else [],
        "en_orden": en_orden, "detalle": detalle, "total": services.calcular_total(detalle),
    })


def _leer_cambios(request, borrador):
    """Cantidad y costo editados en la tabla del detalle (campos cantidad_<id> y costo_<id>)."""
    return {item["producto_id"]: (request.POST.get(f"cantidad_{item['producto_id']}", item["cantidad"]),
                                  request.POST.get(f"costo_{item['producto_id']}", item["costo"]))
            for item in borrador["items"]}


def _guardar_cambios_del_detalle(request, borrador):
    """Si el formulario trae cantidades o costos editados del detalle, se guardan primero (si son válidos)."""
    try:
        services.actualizar_cantidades(borrador, _leer_cambios(request, borrador))
    except ErrorDeNegocio:
        pass


@rol_requerido(COMPRAS)
def orden_nueva(request):
    """CUS16 pasos 1–2: muestra i_GenerarOrden con el borrador actual."""
    return _pantalla_orden(request, _borrador(request))


@rol_requerido(COMPRAS)
@require_POST
def orden_elegir(request):
    """Operación «Ver solicitudes»: fija proveedor y sede de destino (pasos 2–4; alterno 4.1 si no hay)."""
    borrador = _borrador(request)
    encabezado = FormularioEncabezadoOrden(request.POST)
    if not encabezado.is_valid():
        return _pantalla_orden(request, borrador, encabezado=encabezado)
    try:
        cambio = services.elegir_proveedor_y_sede(borrador, encabezado.cleaned_data["proveedor"],
                                                  encabezado.cleaned_data["sede"])
    except ErrorDeNegocio as error:
        encabezado.add_error(error.campo if error.campo in encabezado.fields else None, error.mensaje)
        return _pantalla_orden(request, borrador, encabezado=encabezado)
    _guardar(request, borrador)
    if cambio:
        messages.warning(request, "Cambió la sede: las solicitudes de la sede anterior ya no van en esta orden.")
    return redirect("compras:orden_nueva")


@rol_requerido(COMPRAS)
@require_POST
def orden_agregar_solicitudes(request):
    """Operación «Agregar seleccionadas»."""
    borrador = _borrador(request)
    _guardar_cambios_del_detalle(request, borrador)
    try:
        agregadas = services.agregar_solicitudes(borrador, [int(i) for i in request.POST.getlist("solicitudes") if i.isdigit()])
    except ErrorDeNegocio as error:
        messages.error(request, error.mensaje)
    else:
        _guardar(request, borrador)
        messages.success(request, f"{agregadas} solicitud{'es' if agregadas != 1 else ''} agregada{'s' if agregadas != 1 else ''} a la orden.")
    return redirect("compras:orden_nueva")


@rol_requerido(COMPRAS)
@require_POST
def orden_agregar_producto(request):
    """Operación «Agregar» (producto directo)."""
    borrador = _borrador(request)
    _guardar_cambios_del_detalle(request, borrador)
    formulario = FormularioProductoOrden(request.POST)
    if not formulario.is_valid():
        return _pantalla_orden(request, borrador, form_producto=formulario)
    datos = formulario.cleaned_data
    if request.POST.get("producto_id"):
        producto = obtener_producto_activo(request.POST["producto_id"])
    else:
        coincidencias = list(buscar_producto(datos["texto"])[:15])
        if len(coincidencias) > 1:
            return _pantalla_orden(request, borrador, form_producto=formulario, coincidencias=coincidencias)
        producto = coincidencias[0] if coincidencias else None
    try:
        costo = datos["costo"] if datos["costo"] is not None else (producto.costo if producto else None)
        services.agregar_producto_directo(borrador, producto, datos["cantidad"], costo)
    except ErrorDeNegocio as error:
        formulario.add_error(error.campo if error.campo in formulario.fields else None, error.mensaje)
        return _pantalla_orden(request, borrador, form_producto=formulario)
    _guardar(request, borrador)
    return redirect("compras:orden_nueva")


@rol_requerido(COMPRAS)
@require_POST
def orden_quitar(request, producto_id):
    borrador = _borrador(request)
    _guardar_cambios_del_detalle(request, borrador)   # lo editado en las otras líneas no se pierde
    services.quitar_de_orden(borrador, producto_id)
    _guardar(request, borrador)
    return redirect("compras:orden_nueva")


@rol_requerido(COMPRAS)
@require_POST
def orden_actualizar(request):
    """Operación «Actualizar totales»: guarda las cantidades y costos editados (c_CalcularTotal)."""
    borrador = _borrador(request)
    try:
        services.actualizar_cantidades(borrador, _leer_cambios(request, borrador))
    except ErrorDeNegocio as error:
        return _pantalla_orden(request, borrador, error=error.mensaje)
    _guardar(request, borrador)
    return redirect("compras:orden_nueva")


@rol_requerido(COMPRAS)
@require_POST
def orden_generar(request):
    """Operación «Generar orden» (pasos 8–9; c_GenerarOrden; alterno 8.1)."""
    borrador = _borrador(request)
    try:
        services.actualizar_cantidades(borrador, _leer_cambios(request, borrador))
        _guardar(request, borrador)
        orden = services.generar_orden(request.user, Proveedor.objects.filter(pk=borrador["proveedor_id"]).first(),
                                       Sede.objects.filter(pk=borrador["sede_id"]).first(), borrador["items"])
    except ErrorDeNegocio as error:
        return _pantalla_orden(request, borrador, error=error.mensaje)
    request.session.pop(CLAVE_ORDEN, None)
    messages.success(request, f"Orden {orden.numero} generada. Proveedor: {orden.proveedor.razon_social}")
    return redirect("compras:orden_detalle", pk=orden.pk)


@rol_requerido(COMPRAS)
@require_POST
def orden_cancelar(request):
    """Operación «Cancelar» (alterno 7.1): borra el borrador; las solicitudes siguen pendientes."""
    request.session.pop(CLAVE_ORDEN, None)
    messages.info(request, "Orden cancelada. No se registró nada y las solicitudes siguen pendientes.")
    return redirect("compras:ordenes")


# --- CUS19 Registrar recepción de mercadería (i_RecepcionMercaderia → c_RegistrarRecepcion) ---
@rol_requerido(ALMACENERO)
def recepcion(request):
    """Paso 2: órdenes pendientes de la sede (alterno 2.1). Pasos 3–8: elegir orden, cantidades y guía."""
    sede = request.user.sede
    orden, detalle = services.obtener_detalle_orden(request.POST.get("orden") or request.GET.get("orden"), sede)
    formulario = FormularioRecepcion(request.POST or None)
    errores_filas, cantidades = {}, {}

    if request.method == "POST":
        if orden is None:
            messages.error(request, "Esa orden ya no está pendiente de recepción en su sede.")
            return redirect("compras:recepcion")
        cantidades = {d.pk: request.POST.get(f"cantidad_{d.pk}", "") for d in detalle}
        if formulario.is_valid():
            try:
                nota = services.registrar_recepcion(request.user, orden, cantidades,
                                                    formulario.cleaned_data["guia_remision"],
                                                    formulario.cleaned_data["observaciones"])
            except ErrorDeNegocio as error:
                if error.campo in formulario.fields:
                    formulario.add_error(error.campo, error.mensaje)
                elif error.campo:
                    errores_filas[error.campo] = error.mensaje
                else:
                    formulario.add_error(None, error.mensaje)
            else:
                orden.refresh_from_db()
                messages.success(request, f"Recepción {nota.numero} registrada. La orden {orden.numero} quedó "
                                          f"«{orden.get_estado_display()}» y el stock de {sede} ya se actualizó.")
                return redirect("compras:recepcion")

    filas = [{"d": d, "campo": f"cantidad_{d.pk}", "error": errores_filas.get(f"cantidad_{d.pk}"),
              "valor": cantidades.get(d.pk, d.pendiente)} for d in detalle]
    return render(request, "compras/recepcion.html", {
        "sede": sede, "ordenes": services.obtener_ordenes_pendientes(sede), "orden": orden, "filas": filas,
        "formulario": formulario, "ultimas": services.ultimas_recepciones(sede),
    })
