"""OJO: el stock y los movimientos son de solo lectura en el panel.
El stock solo cambia mediante inventario.services.actualizar_stock() (RN05, RN06)."""

from django.contrib import admin

from .models import DetalleTransferencia, MovimientoInventario, ProductoSede, Transferencia


class SoloLecturaAdmin(admin.ModelAdmin):
    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ProductoSede)
class ProductoSedeAdmin(SoloLecturaAdmin):
    list_display = ("producto", "sede", "stock")
    list_filter = ("sede",)
    search_fields = ("producto__codigo", "producto__nombre")


@admin.register(MovimientoInventario)
class MovimientoInventarioAdmin(SoloLecturaAdmin):
    list_display = ("fecha_hora", "tipo", "producto", "sede", "cantidad", "stock_resultante", "motivo", "documento_referencia", "usuario")
    list_filter = ("tipo", "sede", "motivo")
    search_fields = ("producto__codigo", "producto__nombre", "documento_referencia")


class DetalleTransferenciaInline(admin.TabularInline):
    model = DetalleTransferencia
    extra = 0


@admin.register(Transferencia)
class TransferenciaAdmin(SoloLecturaAdmin):
    list_display = ("numero", "fecha_envio", "sede_origen", "sede_destino", "estado")
    list_filter = ("estado", "sede_origen", "sede_destino")
    inlines = [DetalleTransferenciaInline]
