from django.urls import path

from . import views

app_name = "compras"

urlpatterns = [
    path("proveedores/", views.proveedores, name="proveedores"),
    path("ordenes/", views.ordenes, name="ordenes"),
    path("solicitudes/", views.solicitudes, name="solicitudes"),
    path("recepcion/", views.recepcion, name="recepcion"),
]
