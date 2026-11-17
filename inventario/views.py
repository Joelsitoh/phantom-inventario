from django.contrib import messages
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from django.urls import reverse

from core.errores import ErrorDeNegocio
from core.permisos import ADMIN, ALMACENERO, COMPRAS, TODOS, rol_requerido

from . import services
from .forms import (
    FormularioAjuste, FormularioBuscarProducto, FormularioConsultaStock, FormularioEnvio, FormularioMovimientos,
    FormularioProductoTransferencia,
)


@rol_requerido(*TODOS)
def consultar_stock(request):
    """CUS10 Consultar stock: busca por código, nombre o categoría y muestra el stock por sede."""
    formulario = FormularioConsultaStock(request.GET or None)
    texto = categoria = None
    if formulario.is_valid():
        texto = formulario.cleaned_data["texto"]
        categoria = formulario.cleaned_data["categoria"]
    resultado = services.consultar_stock(request.user, texto, categoria)
    return render(request, "inventario/consultar_stock.html", {
        "formulario": formulario, "hay_filtros": bool(texto or categoria), **resultado,
    })


@rol_requerido(ALMACENERO, COMPRAS)
def alertas(request):
    """CUS14 Consultar alertas de stock mínimo. Almacenero: su sede; Compras: todas o una."""
    from core.models import Sede

    sedes = Sede.objects.filter(activo=True) if request.user.ve_todas_las_sedes else []
    sede = None
    if request.user.ve_todas_las_sedes and request.GET.get("sede", "").isdigit():
        sede = Sede.objects.filter(pk=int(request.GET["sede"])).first()
    return render(request, "inventario/alertas.html", {
        "alertas": services.alertas_stock_minimo(request.user, sede), "sedes": sedes, "sede_elegida": sede,
        "es_almacenero": request.user.rol == ALMACENERO,
    })


@rol_requerido(ALMACENERO)
def ajuste(request):
    """CUS20 Registrar ajuste de inventario (i_AjusteInventario → c_RegistrarAjuste)."""
    sede = request.user.sede
    url_pantalla = reverse("inventario:ajuste")
    busqueda = FormularioBuscarProducto(request.GET if "texto" in request.GET else None)
    producto, coincidencias, no_encontrado = None, [], False

    # Pasos 2-4: buscar el producto (por código o nombre) y mostrar su stock en la sede.
    elegido = request.POST.get("producto") or request.GET.get("producto")
    if elegido:
        producto = services.obtener_producto_activo(elegido)
    elif busqueda.is_bound and busqueda.is_valid():
        coincidencias = list(services.buscar_producto(busqueda.cleaned_data["texto"])[:20])
        if len(coincidencias) == 1:
            producto, coincidencias = coincidencias[0], []
        no_encontrado = not producto and not coincidencias

    # Pasos 5-7: tipo, cantidad y motivo → registrar (flujos alternos 6.1 y 6.2).
    formulario = FormularioAjuste(request.POST or None)
    if request.method == "POST":
        if producto is None:
            messages.error(request, "Seleccione un producto activo antes de registrar el ajuste.")
            return redirect(url_pantalla)
        if formulario.is_valid():
            datos = formulario.cleaned_data
            try:
                movimiento = services.registrar_ajuste(request.user, producto, datos["tipo"], datos["cantidad"], datos["motivo"])
            except ErrorDeNegocio as error:
                formulario.add_error(error.campo if error.campo in formulario.fields else None, error.mensaje)
            else:
                messages.success(request, f"Ajuste registrado. Nuevo stock de «{producto.nombre}» en {sede}: "
                                          f"{movimiento.stock_resultante}.")
                return redirect(f"{url_pantalla}?producto={producto.pk}")

    return render(request, "inventario/ajuste.html", {
        "sede": sede, "busqueda": busqueda, "producto": producto, "coincidencias": coincidencias,
        "no_encontrado": no_encontrado, "formulario": formulario,
        "stock_actual": services.stock_en_sede(producto, sede) if producto else None,
        "ultimos": services.ultimos_ajustes(sede),
    })


# --- i_ListadoTransferencias (CUS21 paso 1 y CUS22) ---
CLAVE_TRANSFERENCIA = "transferencia_borrador"


@rol_requerido(ALMACENERO)
def transferencias(request):
    """Lista lo que hay por recibir en la sede (CUS22) y el historial de envíos y recepciones."""
    por_recibir, historial = services.listar_transferencias(request.user.sede)
    pagina = Paginator(historial, 25).get_page(request.GET.get("pagina"))
    return render(request, "inventario/transferencias.html", {
        "sede": request.user.sede, "por_recibir": por_recibir, "pagina": pagina})


@rol_requerido(ALMACENERO)
def transferencia_detalle(request, pk):
    """Detalle de una transferencia; si es para la sede del usuario y está «Enviada», permite confirmarla."""
    transferencia = services.obtener_transferencia(pk, request.user.sede)
    if transferencia is None:
        raise Http404("Transferencia no encontrada")
    return render(request, "inventario/transferencia_detalle.html", {
        "t": transferencia, "confirmable": services.se_puede_confirmar(transferencia, request.user)})


# --- CUS22 Confirmar recepción de transferencia ---
@rol_requerido(ALMACENERO)
@require_POST
def transferencia_confirmar(request, pk):
    transferencia = services.obtener_transferencia(pk, request.user.sede)
    if transferencia is None:
        raise Http404("Transferencia no encontrada")
    try:
        services.confirmar_recepcion_transferencia(request.user, transferencia)
    except ErrorDeNegocio as error:
        messages.error(request, error.mensaje)
    else:
        messages.success(request, f"Transferencia {transferencia.numero} recibida. El stock de {request.user.sede} ya se actualizó.")
    return redirect("inventario:transferencia_detalle", pk=transferencia.pk)


# --- CUS21 Registrar transferencia (i_RegistrarTransferencia) ---
def _borrador_tr(request):
    return request.session.get(CLAVE_TRANSFERENCIA) or services.borrador_transferencia_vacio()


def _guardar_tr(request, borrador):
    request.session[CLAVE_TRANSFERENCIA] = borrador
    request.session.modified = True


def _pantalla_transferencia(request, borrador, form_producto=None, form_envio=None, coincidencias=None, error=None):
    sede = request.user.sede
    return render(request, "inventario/transferencia_nueva.html", {
        "sede": sede, "detalle": services.detalle_de_transferencia(borrador), "coincidencias": coincidencias or [],
        "form_producto": form_producto or FormularioProductoTransferencia(initial={"cantidad": 1}),
        "form_envio": form_envio or FormularioEnvio(sede_origen=sede, initial={"sede_destino": borrador.get("sede_destino_id")}),
        "error": error,
    })


@rol_requerido(ALMACENERO)
def transferencia_nueva(request):
    """CUS21 pasos 1-2: sede de origen fija (la del usuario) y detalle en armado."""
    return _pantalla_transferencia(request, _borrador_tr(request))


@rol_requerido(ALMACENERO)
@require_POST
def transferencia_agregar(request):
    """Operación «Agregar» (pasos 3-5; c_VerificarStock en la sede de origen; alterno 5.1)."""
    borrador = _borrador_tr(request)
    sede = request.user.sede
    formulario = FormularioProductoTransferencia(request.POST)
    if not formulario.is_valid():
        return _pantalla_transferencia(request, borrador, form_producto=formulario)
    if request.POST.get("producto_id"):
        producto = services.obtener_producto_activo(request.POST["producto_id"])
    else:
        coincidencias = services.productos_para_transferir(formulario.cleaned_data["texto"], sede)
        if len(coincidencias) > 1:
            return _pantalla_transferencia(request, borrador, form_producto=formulario, coincidencias=coincidencias)
        producto = coincidencias[0]["producto"] if coincidencias else None
    try:
        services.agregar_a_transferencia(borrador, producto, formulario.cleaned_data["cantidad"], sede)
    except ErrorDeNegocio as error:
        formulario.add_error(error.campo if error.campo in formulario.fields else None, error.mensaje)
        return _pantalla_transferencia(request, borrador, form_producto=formulario)
    _guardar_tr(request, borrador)
    return redirect("inventario:transferencia_nueva")


@rol_requerido(ALMACENERO)
@require_POST
def transferencia_quitar(request, producto_id):
    """Operación «Quitar» (alterno 6.1)."""
    _guardar_tr(request, services.quitar_de_transferencia(_borrador_tr(request), producto_id))
    return redirect("inventario:transferencia_nueva")


@rol_requerido(ALMACENERO)
@require_POST
def transferencia_destino(request):
    """Guarda la sede de destino en el borrador apenas se elige (así no se pierde al agregar productos)."""
    borrador = _borrador_tr(request)
    form_envio = FormularioEnvio(request.POST, sede_origen=request.user.sede)
    destino = form_envio.cleaned_data["sede_destino"] if form_envio.is_valid() else None
    borrador["sede_destino_id"] = destino.pk if destino else None
    _guardar_tr(request, borrador)
    return redirect("inventario:transferencia_nueva")


@rol_requerido(ALMACENERO)
@require_POST
def transferencia_registrar(request):
    """Operación «Registrar envío» (pasos 7-8; c_RegistrarTransferencia; alterno 7.1)."""
    borrador = _borrador_tr(request)
    form_envio = FormularioEnvio(request.POST, sede_origen=request.user.sede)
    destino = form_envio.cleaned_data["sede_destino"] if form_envio.is_valid() else None
    borrador["sede_destino_id"] = destino.pk if destino else None
    _guardar_tr(request, borrador)
    try:
        transferencia = services.registrar_transferencia(request.user, destino, borrador["items"])
    except ErrorDeNegocio as error:
        if error.campo in form_envio.fields:
            form_envio.add_error(error.campo, error.mensaje)
            return _pantalla_transferencia(request, borrador, form_envio=form_envio)
        return _pantalla_transferencia(request, borrador, form_envio=form_envio, error=error.mensaje)
    request.session.pop(CLAVE_TRANSFERENCIA, None)
    messages.success(request, f"Transferencia {transferencia.numero} enviada a {transferencia.sede_destino}. "
                              f"El stock de {transferencia.sede_origen} ya se descontó.")
    return redirect("inventario:transferencia_detalle", pk=transferencia.pk)


@rol_requerido(ALMACENERO)
@require_POST
def transferencia_cancelar(request):
    """Operación «Cancelar» (alterno 6.2): borra el borrador, no registra nada."""
    request.session.pop(CLAVE_TRANSFERENCIA, None)
    messages.info(request, "Transferencia cancelada. No se registró nada.")
    return redirect("inventario:transferencias")


@rol_requerido(ADMIN, ALMACENERO)
def movimientos(request):
    """CUS23 Consultar movimientos (solo lectura). El almacenero solo ve su sede."""
    formulario = FormularioMovimientos(request.GET or None, usuario=request.user)
    filtros = formulario.cleaned_data if formulario.is_bound and formulario.is_valid() else {}
    try:
        consulta = services.consultar_movimientos(
            request.user, texto=filtros.get("texto", ""), sede=filtros.get("sede"), tipo=filtros.get("tipo", ""),
            desde=filtros.get("desde"), hasta=filtros.get("hasta"),
        )
    except ErrorDeNegocio as error:
        formulario.add_error(error.campo if error.campo in formulario.fields else None, error.mensaje)
        consulta = []
    pagina = Paginator(consulta, 50).get_page(request.GET.get("pagina"))
    parametros = request.GET.copy()
    parametros.pop("pagina", None)
    return render(request, "inventario/movimientos.html", {
        "formulario": formulario, "pagina": pagina,
        "filas": [{"m": m, "entrada": services.es_entrada(m.tipo)} for m in pagina],
        "ve_todas": request.user.ve_todas_las_sedes, "hay_filtros": any(filtros.values()) if filtros else False,
        "parametros": parametros.urlencode(),
    })
