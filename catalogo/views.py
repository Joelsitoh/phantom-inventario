"""Vistas del catálogo: CUS04 Categorías y CUS05–CUS08 Productos (solo reciben, llaman al servicio y muestran)."""

from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from core.mantenimiento import Columna, Mantenimiento, vista_cambiar_estado, vista_formulario, vista_lista
from core.permisos import ADMIN, rol_requerido
from core.templatetags.phantom import soles

from . import services
from .forms import FormularioCategoria, FormularioModificarProducto, FormularioProducto
from .models import Categoria, Producto

CATEGORIAS = Mantenimiento(
    titulo="Categorías", singular="categoría", femenino=True, caso="CUS04",
    descripcion="Agrupan los productos del catálogo. Una categoría inactiva no se ofrece para productos nuevos.",
    urls={"lista": "catalogo:categorias", "nuevo": "catalogo:categoria_nueva",
          "modificar": "catalogo:categoria_modificar", "estado": "catalogo:categoria_estado"},
    formulario_registro=FormularioCategoria, formulario_modificacion=FormularioCategoria,
    titulo_registro="Nueva categoría", titulo_modificacion="Modificar categoría",
    columnas=[Columna("Nombre", lambda c: c.nombre, "celda-principal"),
              Columna("Descripción", lambda c: c.descripcion or "Sin descripción", "texto-tenue")],
    listar=services.listar_categorias, registrar=services.registrar_categoria,
    modificar=services.modificar_categoria, cambiar_estado=services.cambiar_estado_categoria,
    texto_busqueda="Nombre o descripción",
)

PRODUCTOS = Mantenimiento(
    titulo="Productos", singular="producto", femenino=False, caso="CUS05–CUS08",
    descripcion="Catálogo de la cadena. Un producto nuevo nace con stock 0 en todas las sedes.",
    urls={"lista": "catalogo:productos", "nuevo": "catalogo:producto_nuevo",
          "modificar": "catalogo:producto_modificar", "estado": "catalogo:producto_estado"},
    formulario_registro=FormularioProducto, formulario_modificacion=FormularioModificarProducto,
    titulo_registro="Registrar producto", titulo_modificacion="Modificar producto",
    secciones=[("Identificación", ["codigo", "nombre", "descripcion"]),
               ("Clasificación", ["categoria", "plataforma", "marca"]),
               ("Precios y stock", ["precio_venta", "costo", "stock_minimo"])],
    columnas=[Columna("Código", lambda p: p.codigo, "celda-codigo"),
              Columna("Nombre", lambda p: p.nombre, "celda-principal"),
              Columna("Categoría", lambda p: p.categoria),
              Columna("Plataforma", lambda p: p.get_plataforma_display()),
              Columna("Marca", lambda p: p.marca),
              Columna("Precio", lambda p: soles(p.precio_venta), "num")],
    listar=services.listar_productos, registrar=services.registrar_producto,
    modificar=services.modificar_producto, cambiar_estado=services.cambiar_estado_producto,
    texto_busqueda="Código, nombre, marca o categoría",
)


# --- CUS04 Gestionar categorías ---
@rol_requerido(ADMIN)
def categorias(request):
    return vista_lista(request, CATEGORIAS)


@rol_requerido(ADMIN)
def categoria_nueva(request):
    return vista_formulario(request, CATEGORIAS)


@rol_requerido(ADMIN)
def categoria_modificar(request, pk):
    return vista_formulario(request, CATEGORIAS, get_object_or_404(Categoria, pk=pk))


@rol_requerido(ADMIN)
@require_POST
def categoria_estado(request, pk):
    return vista_cambiar_estado(request, CATEGORIAS, get_object_or_404(Categoria, pk=pk))


# --- CUS06 Listar productos (i_ListadoProductos) ---
@rol_requerido(ADMIN)
def productos(request):
    return vista_lista(request, PRODUCTOS)


# --- CUS05 Registrar producto (i_RegistrarProducto → c_RegistrarProducto) ---
@rol_requerido(ADMIN)
def producto_nuevo(request):
    return vista_formulario(request, PRODUCTOS)


# --- CUS07 Modificar producto ---
@rol_requerido(ADMIN)
def producto_modificar(request, pk):
    return vista_formulario(request, PRODUCTOS, get_object_or_404(Producto, pk=pk))


# --- CUS08 Desactivar producto (y reactivar) ---
@rol_requerido(ADMIN)
@require_POST
def producto_estado(request, pk):
    return vista_cambiar_estado(request, PRODUCTOS, get_object_or_404(Producto, pk=pk))
