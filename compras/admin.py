from django.contrib import admin

from .models import (
    DetalleNotaRecepcion, DetalleOrdenCompra, NotaRecepcion, OrdenCompra, Proveedor, SolicitudReposicion,
)


@admin.register(Proveedor)
class ProveedorAdmin(admin.ModelAdmin):
    list_display = ("ruc", "razon_social", "telefono", "contacto", "activo")
    list_filter = ("activo",)
    search_fields = ("ruc", "razon_social")


@admin.register(SolicitudReposicion)
class SolicitudReposicionAdmin(admin.ModelAdmin):
    list_display = ("numero", "fecha", "sede", "producto", "cantidad_solicitada", "estado", "orden_compra")
    list_filter = ("estado", "sede")


class DetalleOrdenCompraInline(admin.TabularInline):
    model = DetalleOrdenCompra
    extra = 0


@admin.register(OrdenCompra)
class OrdenCompraAdmin(admin.ModelAdmin):
    list_display = ("numero", "fecha", "proveedor", "sede_destino", "total", "estado")
    list_filter = ("estado", "sede_destino", "proveedor")
    search_fields = ("numero",)
    inlines = [DetalleOrdenCompraInline]


class DetalleNotaRecepcionInline(admin.TabularInline):
    model = DetalleNotaRecepcion
    extra = 0


@admin.register(NotaRecepcion)
class NotaRecepcionAdmin(admin.ModelAdmin):
    """La recepción suma stock: se registra desde su pantalla (E8); aquí solo se consulta."""

    list_display = ("numero", "fecha", "orden_compra", "guia_remision", "almacenero")
    search_fields = ("numero", "guia_remision")
    inlines = [DetalleNotaRecepcionInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
