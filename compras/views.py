from core.permisos import ALMACENERO, COMPRAS, rol_requerido
from core.views import pagina_en_construccion


@rol_requerido(COMPRAS)
def proveedores(request):  # CUS09 – se construye en E4
    return pagina_en_construccion(request, "Proveedores", "CUS09", "E4")


@rol_requerido(COMPRAS)
def ordenes(request):  # CUS16–CUS18 (i_ListadoOrdenes) – se construye en E7
    return pagina_en_construccion(request, "Órdenes de compra", "CUS16–CUS18", "E7")


@rol_requerido(ALMACENERO)
def solicitudes(request):  # CUS15 – se construye en E7
    return pagina_en_construccion(request, "Solicitudes de reposición", "CUS15", "E7")


@rol_requerido(ALMACENERO)
def recepcion(request):  # CUS19 (i_RecepcionMercaderia) – se construye en E8
    return pagina_en_construccion(request, "Recepción de mercadería", "CUS19", "E8")
