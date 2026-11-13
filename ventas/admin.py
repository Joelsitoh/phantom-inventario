from django.contrib import admin

from .models import Cliente, ComprobanteVenta, DetalleComprobante


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ("nombre", "tipo_documento", "numero_documento")
    search_fields = ("nombre", "numero_documento")


class DetalleComprobanteInline(admin.TabularInline):
    model = DetalleComprobante
    extra = 0
    can_delete = False


@admin.register(ComprobanteVenta)
class ComprobanteVentaAdmin(admin.ModelAdmin):
    """Las ventas se registran desde la pantalla de venta (descuentan stock); aquí solo se consultan."""

    list_display = ("numero", "fecha", "cliente", "vendedor", "sede", "total")
    list_filter = ("sede",)
    search_fields = ("numero", "cliente__nombre")
    inlines = [DetalleComprobanteInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
