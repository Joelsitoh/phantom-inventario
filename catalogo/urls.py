from django.urls import path

from . import views

app_name = "catalogo"

urlpatterns = [
    path("categorias/", views.categorias, name="categorias"),
    path("productos/", views.productos, name="productos"),
]
