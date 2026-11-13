from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from core.mantenimiento import Columna, Mantenimiento, vista_cambiar_estado, vista_formulario, vista_lista
from core.permisos import ALMACENERO, COMPRAS, rol_requerido
from core.views import pagina_en_construccion

from . import services
from .forms import FormularioProveedor
from .models import Proveedor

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


@rol_requerido(COMPRAS)
def ordenes(request):  # CUS16–CUS18 (i_ListadoOrdenes) – se construye en E7
    return pagina_en_construccion(request, "Órdenes de compra", "CUS16–CUS18", "E7")


@rol_requerido(ALMACENERO)
def solicitudes(request):  # CUS15 – se construye en E7
    return pagina_en_construccion(request, "Solicitudes de reposición", "CUS15", "E7")


@rol_requerido(ALMACENERO)
def recepcion(request):  # CUS19 (i_RecepcionMercaderia) – se construye en E8
    return pagina_en_construccion(request, "Recepción de mercadería", "CUS19", "E8")
