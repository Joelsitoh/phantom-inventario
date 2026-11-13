from django.contrib import admin

from .models import Categoria, Producto


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "activo")
    list_filter = ("activo",)
    search_fields = ("nombre",)


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "categoria", "plataforma", "marca", "precio_venta", "stock_minimo", "activo")
    list_filter = ("activo", "categoria", "plataforma")
    search_fields = ("codigo", "nombre", "marca")
