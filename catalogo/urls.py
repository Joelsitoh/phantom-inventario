from django.urls import path

from . import views

app_name = "catalogo"

urlpatterns = [
    path("categorias/", views.categorias, name="categorias"),
    path("categorias/nueva/", views.categoria_nueva, name="categoria_nueva"),
    path("categorias/<int:pk>/modificar/", views.categoria_modificar, name="categoria_modificar"),
    path("categorias/<int:pk>/estado/", views.categoria_estado, name="categoria_estado"),
    path("productos/", views.productos, name="productos"),
    path("productos/nuevo/", views.producto_nuevo, name="producto_nuevo"),
    path("productos/<int:pk>/modificar/", views.producto_modificar, name="producto_modificar"),
    path("productos/<int:pk>/estado/", views.producto_estado, name="producto_estado"),
]
