"""Vistas de ventas: CUS12 Registrar venta (+ CUS11, CUS13).

Cada botón de i_RegistrarVenta es una operación con su propia dirección (Agregar, Quitar,
Buscar cliente, Confirmar venta, Cancelar). Las vistas solo reciben la petición, guardan el
borrador en la sesión, llaman al servicio y muestran la pantalla: no hay reglas aquí.
"""

from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.errores import ErrorDeNegocio
from core.permisos import VENDEDOR, rol_requerido
from inventario.services import obtener_producto_activo

from . import services
from .forms import FormularioAgregarProducto, FormularioClienteVenta

CLAVE_BORRADOR = "venta_borrador"


def _borrador(request):
    return request.session.get(CLAVE_BORRADOR) or services.borrador_vacio()


def _guardar(request, borrador):
    request.session[CLAVE_BORRADOR] = borrador
    request.session.modified = True


def _recordar_cliente(request, borrador):
    """Lo escrito en «Cliente» viaja con Agregar y Quitar (phantom.js) y se guarda en el borrador."""
    if "numero_documento" in request.POST:
        services.recordar_cliente_escrito(borrador, request.POST.get("tipo_documento"),
                                          request.POST.get("numero_documento"), request.POST.get("nombre"))
        _guardar(request, borrador)


def _pantalla(request, borrador, form_producto=None, form_cliente=None, coincidencias=None, error_venta=None):
    """Arma i_RegistrarVenta con el detalle y el total recalculados (c_CalcularTotal)."""
    detalle, retirados = services.detalle_del_borrador(borrador)
    if retirados:
        _guardar(request, borrador)
        messages.warning(request, f"Se quitó de la venta: {', '.join(retirados)} (ya no está activo).")
    cliente = borrador["cliente"]
    return render(request, "ventas/registrar_venta.html", {
        "sede": request.user.sede, "fecha": timezone.localdate(),
        "form_producto": form_producto or FormularioAgregarProducto(initial={"cantidad": 1}),
        "form_cliente": form_cliente or FormularioClienteVenta(initial={
            "tipo_documento": cliente["tipo"], "numero_documento": cliente["numero"], "nombre": cliente["nombre"]}),
        "cliente": cliente, "coincidencias": coincidencias or [], "error_venta": error_venta,
        "detalle": detalle, "total": services.calcular_total(detalle),
        "unidades": sum(linea["cantidad"] for linea in detalle),
    })


# --- i_RegistrarVenta ---
@rol_requerido(VENDEDOR)
def registrar_venta(request):
    """CUS12 paso 1–2: muestra la pantalla con el borrador actual."""
    return _pantalla(request, _borrador(request))


# --- Operación «Agregar» (pasos 3–4; c_VerificarStock; alternos 4.1 y 4.2) ---
@rol_requerido(VENDEDOR)
@require_POST
def agregar_producto(request):
    borrador = _borrador(request)
    _recordar_cliente(request, borrador)
    sede = request.user.sede
    formulario = FormularioAgregarProducto(request.POST)
    if not formulario.is_valid():
        return _pantalla(request, borrador, form_producto=formulario)
    cantidad = formulario.cleaned_data["cantidad"]

    if request.POST.get("producto_id"):              # eligió una de varias coincidencias
        producto, coincidencias = obtener_producto_activo(request.POST["producto_id"]), []
    else:
        coincidencias = services.productos_para_vender(formulario.cleaned_data["texto"], sede)
        producto = coincidencias[0]["producto"] if len(coincidencias) == 1 else None
        if len(coincidencias) > 1:
            return _pantalla(request, borrador, form_producto=formulario, coincidencias=coincidencias)

    try:
        services.agregar_al_borrador(borrador, producto, cantidad, sede)
    except ErrorDeNegocio as error:
        formulario.add_error(error.campo if error.campo in formulario.fields else None, error.mensaje)
        return _pantalla(request, borrador, form_producto=formulario)
    _guardar(request, borrador)
    messages.success(request, f"Agregado: {producto.nombre} x{cantidad}.")
    return redirect("ventas:registrar_venta")


# --- Operación «Quitar» (alterno 5.1) ---
@rol_requerido(VENDEDOR)
@require_POST
def quitar_producto(request, producto_id):
    borrador = _borrador(request)
    _recordar_cliente(request, borrador)
    _guardar(request, services.quitar_del_borrador(borrador, producto_id))
    return redirect("ventas:registrar_venta")


# --- Operación «Buscar cliente» (paso 5; c_BuscarCliente) ---
@rol_requerido(VENDEDOR)
@require_POST
def buscar_cliente(request):
    borrador = _borrador(request)
    formulario = FormularioClienteVenta(request.POST)
    if formulario.is_valid():
        datos = formulario.cleaned_data
        try:
            cliente = services.guardar_cliente_en_borrador(borrador, datos["tipo_documento"],
                                                           datos["numero_documento"], datos["nombre"])
        except ErrorDeNegocio as error:
            formulario.add_error(error.campo if error.campo in formulario.fields else None, error.mensaje)
            return _pantalla(request, borrador, form_cliente=formulario)
        _guardar(request, borrador)
        if cliente:
            messages.info(request, f"Cliente registrado: {cliente.nombre}.")
        else:
            messages.info(request, "Cliente nuevo: escriba su nombre o razón social antes de confirmar.")
        return redirect("ventas:registrar_venta")
    return _pantalla(request, borrador, form_cliente=formulario)


# --- Operación «Confirmar venta» (pasos 6–8; c_RegistrarVenta → c_GenerarComprobante; alterno 6.1) ---
@rol_requerido(VENDEDOR)
@require_POST
def confirmar_venta(request):
    borrador = _borrador(request)
    formulario = FormularioClienteVenta(request.POST)
    if not formulario.is_valid():
        return _pantalla(request, borrador, form_cliente=formulario)
    datos = formulario.cleaned_data
    try:
        comprobante = services.registrar_venta(
            request.user, {"tipo": datos["tipo_documento"], "numero": datos["numero_documento"],
                           "nombre": datos["nombre"] or borrador["cliente"].get("nombre", "")},
            borrador["items"])
    except ErrorDeNegocio as error:
        if error.campo in formulario.fields:
            formulario.add_error(error.campo, error.mensaje)
            return _pantalla(request, borrador, form_cliente=formulario)
        return _pantalla(request, borrador, form_cliente=formulario, error_venta=error.mensaje)
    request.session.pop(CLAVE_BORRADOR, None)
    messages.success(request, f"Venta registrada. Comprobante {comprobante.numero}.")
    return redirect("ventas:comprobante", pk=comprobante.pk)


# --- Operación «Cancelar» (alterno 5.2): borra el borrador, no registra nada ---
@rol_requerido(VENDEDOR)
@require_POST
def cancelar_venta(request):
    request.session.pop(CLAVE_BORRADOR, None)
    messages.info(request, "Venta cancelada. No se registró nada.")
    return redirect("ventas:registrar_venta")


# --- i_ComprobanteVenta (CUS13) ---
@rol_requerido(VENDEDOR)
def comprobante(request, pk):
    encontrado = services.obtener_comprobante(pk, request.user)
    if encontrado is None:
        raise Http404("Comprobante no encontrado")
    return render(request, "ventas/comprobante.html", {"c": encontrado})


@rol_requerido(VENDEDOR)
def comprobante_pdf(request, pk):
    """«Descargar PDF» del comprobante."""
    from xhtml2pdf import pisa

    encontrado = services.obtener_comprobante(pk, request.user)
    if encontrado is None:
        raise Http404("Comprobante no encontrado")
    html = render_to_string("ventas/comprobante_pdf.html", {"c": encontrado})
    respuesta = HttpResponse(content_type="application/pdf")
    respuesta["Content-Disposition"] = f'attachment; filename="{encontrado.numero}.pdf"'
    resultado = pisa.CreatePDF(html, dest=respuesta, encoding="utf-8")
    if resultado.err:
        raise Http404("No se pudo generar el PDF")
    return respuesta
