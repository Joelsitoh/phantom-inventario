from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.urls import reverse

from core.errores import ErrorDeNegocio
from core.permisos import ADMIN, ALMACENERO, COMPRAS, TODOS, rol_requerido
from core.views import pagina_en_construccion

from . import services
from .forms import FormularioAjuste, FormularioBuscarProducto, FormularioConsultaStock, FormularioMovimientos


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

    # Pasos 2–4: buscar el producto (por código o nombre) y mostrar su stock en la sede.
    elegido = request.POST.get("producto") or request.GET.get("producto")
    if elegido:
        producto = services.obtener_producto_activo(elegido)
    elif busqueda.is_bound and busqueda.is_valid():
        coincidencias = list(services.buscar_producto(busqueda.cleaned_data["texto"])[:20])
        if len(coincidencias) == 1:
            producto, coincidencias = coincidencias[0], []
        no_encontrado = not producto and not coincidencias

    # Pasos 5–7: tipo, cantidad y motivo → registrar (flujos alternos 6.1 y 6.2).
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


@rol_requerido(ALMACENERO)
def transferencias(request):  # CUS21, CUS22 (i_ListadoTransferencias) – se construye en E9
    return pagina_en_construccion(request, "Transferencias", "CUS21, CUS22", "E9")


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
