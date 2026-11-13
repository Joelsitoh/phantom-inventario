"""Direcciones del sistema PHANTOM: una sección por app (componente)."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),  # panel técnico, solo superusuario
    path("", include("core.urls")),
    path("catalogo/", include("catalogo.urls")),
    path("inventario/", include("inventario.urls")),
    path("ventas/", include("ventas.urls")),
    path("compras/", include("compras.urls")),
    path("reportes/", include("reportes.urls")),
]
# Las páginas de error usan templates/403.html y templates/404.html.
