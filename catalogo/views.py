from core.permisos import ADMIN, rol_requerido
from core.views import pagina_en_construccion


@rol_requerido(ADMIN)
def categorias(request):  # CUS04 – se construye en E4
    return pagina_en_construccion(request, "Categorías", "CUS04", "E4")


@rol_requerido(ADMIN)
def productos(request):  # CUS05–CUS08 (i_ListadoProductos) – se construye en E4
    return pagina_en_construccion(request, "Productos", "CUS05–CUS08", "E4")
