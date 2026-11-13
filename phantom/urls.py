"""Direcciones del sistema PHANTOM: una sección por app (componente)."""

from django.contrib import admin
from django.contrib.auth.decorators import login_not_required
from django.templatetags.static import static
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("admin/", admin.site.urls),  # panel técnico, solo superusuario
    # Los navegadores piden /favicon.ico por su cuenta: se les entrega el logo (sin exigir sesión).
    path("favicon.ico", login_not_required(RedirectView.as_view(url=static("img/logo.svg"), permanent=True))),
    path("", include("core.urls")),
    path("catalogo/", include("catalogo.urls")),
    path("inventario/", include("inventario.urls")),
    path("ventas/", include("ventas.urls")),
    path("compras/", include("compras.urls")),
    path("reportes/", include("reportes.urls")),
]
# Las páginas de error usan templates/403.html y templates/404.html.
