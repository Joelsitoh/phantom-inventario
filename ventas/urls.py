from django.urls import path

from . import views

app_name = "ventas"

urlpatterns = [
    path("registrar/", views.registrar_venta, name="registrar_venta"),
    path("registrar/agregar/", views.agregar_producto, name="venta_agregar"),
    path("registrar/quitar/<int:producto_id>/", views.quitar_producto, name="venta_quitar"),
    path("registrar/cliente/", views.buscar_cliente, name="venta_cliente"),
    path("registrar/confirmar/", views.confirmar_venta, name="venta_confirmar"),
    path("registrar/cancelar/", views.cancelar_venta, name="venta_cancelar"),
    path("comprobantes/<int:pk>/", views.comprobante, name="comprobante"),
    path("comprobantes/<int:pk>/pdf/", views.comprobante_pdf, name="comprobante_pdf"),
]
