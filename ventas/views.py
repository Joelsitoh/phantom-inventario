from core.permisos import VENDEDOR, rol_requerido
from core.views import pagina_en_construccion


@rol_requerido(VENDEDOR)
def registrar_venta(request):  # CUS12 + CUS11 + CUS13 (i_RegistrarVenta) – se construye en E6
    return pagina_en_construccion(request, "Registrar venta", "CUS12, CUS13", "E6")
