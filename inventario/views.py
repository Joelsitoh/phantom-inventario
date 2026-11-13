from django.shortcuts import render

from core.permisos import ADMIN, ALMACENERO, COMPRAS, TODOS, rol_requerido
from core.views import pagina_en_construccion

from . import services
from .forms import FormularioConsultaStock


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
def alertas(request):  # CUS14 – se construye en E7
    return pagina_en_construccion(request, "Alertas de stock mínimo", "CUS14", "E7")


@rol_requerido(ALMACENERO)
def ajuste(request):  # CUS20 (i_AjusteInventario) – se construye en E5
    return pagina_en_construccion(request, "Ajuste de inventario", "CUS20", "E5")


@rol_requerido(ALMACENERO)
def transferencias(request):  # CUS21, CUS22 (i_ListadoTransferencias) – se construye en E9
    return pagina_en_construccion(request, "Transferencias", "CUS21, CUS22", "E9")


@rol_requerido(ADMIN, ALMACENERO)
def movimientos(request):  # CUS23 – se construye en E5
    return pagina_en_construccion(request, "Movimientos de inventario", "CUS23", "E5")
