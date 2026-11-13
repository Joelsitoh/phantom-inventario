from django.urls import path

from . import views

app_name = "compras"

urlpatterns = [
    path("proveedores/", views.proveedores, name="proveedores"),
    path("proveedores/nuevo/", views.proveedor_nuevo, name="proveedor_nuevo"),
    path("proveedores/<int:pk>/modificar/", views.proveedor_modificar, name="proveedor_modificar"),
    path("proveedores/<int:pk>/estado/", views.proveedor_estado, name="proveedor_estado"),
    path("ordenes/", views.ordenes, name="ordenes"),
    path("solicitudes/", views.solicitudes, name="solicitudes"),
    path("recepcion/", views.recepcion, name="recepcion"),
]
