from django.urls import path

from . import views

app_name = "inventario"

urlpatterns = [
    path("stock/", views.consultar_stock, name="consultar_stock"),
    path("alertas/", views.alertas, name="alertas"),
    path("ajustes/", views.ajuste, name="ajuste"),
    path("transferencias/", views.transferencias, name="transferencias"),
    path("movimientos/", views.movimientos, name="movimientos"),
]
