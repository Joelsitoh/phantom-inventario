from django.urls import path

from . import views

app_name = "inventario"

urlpatterns = [
    path("stock/", views.consultar_stock, name="consultar_stock"),
    path("alertas/", views.alertas, name="alertas"),
    path("ajustes/", views.ajuste, name="ajuste"),
    path("transferencias/", views.transferencias, name="transferencias"),
    path("transferencias/nueva/", views.transferencia_nueva, name="transferencia_nueva"),
    path("transferencias/nueva/agregar/", views.transferencia_agregar, name="transferencia_agregar"),
    path("transferencias/nueva/quitar/<int:producto_id>/", views.transferencia_quitar, name="transferencia_quitar"),
    path("transferencias/nueva/destino/", views.transferencia_destino, name="transferencia_destino"),
    path("transferencias/nueva/registrar/", views.transferencia_registrar, name="transferencia_registrar"),
    path("transferencias/nueva/cancelar/", views.transferencia_cancelar, name="transferencia_cancelar"),
    path("transferencias/<int:pk>/", views.transferencia_detalle, name="transferencia_detalle"),
    path("transferencias/<int:pk>/confirmar/", views.transferencia_confirmar, name="transferencia_confirmar"),
    path("movimientos/", views.movimientos, name="movimientos"),
]
