"""Panel técnico /admin: solo para el superusuario (herramienta de respaldo, no es parte del menú)."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Sede, Usuario

admin.site.site_header = "PHANTOM – Panel técnico"
admin.site.site_title = "PHANTOM"


@admin.register(Sede)
class SedeAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "ciudad", "activo")
    list_filter = ("activo", "ciudad")
    search_fields = ("codigo", "nombre", "ciudad")


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ("username", "first_name", "last_name", "dni", "rol", "sede", "is_active")
    list_filter = ("rol", "sede", "is_active")
    search_fields = ("username", "first_name", "last_name", "dni")
    fieldsets = UserAdmin.fieldsets + (("Datos de PHANTOM", {"fields": ("dni", "rol", "sede")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Datos de PHANTOM", {"fields": ("first_name", "last_name", "dni", "rol", "sede")}),
    )
