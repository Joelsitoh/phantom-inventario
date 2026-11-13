from core.permisos import ADMIN, rol_requerido
from core.views import pagina_en_construccion


@rol_requerido(ADMIN)
def reportes(request):  # CUS24, CUS25 (i_Reportes) – se construye en E10
    return pagina_en_construccion(request, "Reportes de inventario", "CUS24, CUS25", "E10")
