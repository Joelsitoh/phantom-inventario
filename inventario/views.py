from core.permisos import ADMIN, ALMACENERO, COMPRAS, TODOS, rol_requerido
from core.views import pagina_en_construccion


@rol_requerido(*TODOS)
def consultar_stock(request):  # CUS10 – se construye en E3
    return pagina_en_construccion(request, "Consultar stock", "CUS10", "E3")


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
