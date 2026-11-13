from django.urls import path

from . import views

app_name = "compras"

urlpatterns = [
    path("proveedores/", views.proveedores, name="proveedores"),
    path("proveedores/nuevo/", views.proveedor_nuevo, name="proveedor_nuevo"),
    path("proveedores/<int:pk>/modificar/", views.proveedor_modificar, name="proveedor_modificar"),
    path("proveedores/<int:pk>/estado/", views.proveedor_estado, name="proveedor_estado"),
    path("solicitudes/", views.solicitudes, name="solicitudes"),
    path("ordenes/", views.ordenes, name="ordenes"),
    path("ordenes/nueva/", views.orden_nueva, name="orden_nueva"),
    path("ordenes/nueva/elegir/", views.orden_elegir, name="orden_elegir"),
    path("ordenes/nueva/solicitudes/", views.orden_agregar_solicitudes, name="orden_agregar_solicitudes"),
    path("ordenes/nueva/producto/", views.orden_agregar_producto, name="orden_agregar_producto"),
    path("ordenes/nueva/quitar/<int:producto_id>/", views.orden_quitar, name="orden_quitar"),
    path("ordenes/nueva/actualizar/", views.orden_actualizar, name="orden_actualizar"),
    path("ordenes/nueva/generar/", views.orden_generar, name="orden_generar"),
    path("ordenes/nueva/cancelar/", views.orden_cancelar, name="orden_cancelar"),
    path("ordenes/<int:pk>/", views.orden_detalle, name="orden_detalle"),
    path("ordenes/<int:pk>/pdf/", views.orden_pdf, name="orden_pdf"),
    path("ordenes/<int:pk>/anular/", views.orden_anular, name="orden_anular"),
    path("recepcion/", views.recepcion, name="recepcion"),
]
