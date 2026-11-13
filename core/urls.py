from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.principal, name="principal"),
    path("iniciar-sesion/", views.IniciarSesion.as_view(), name="iniciar_sesion"),
    path("cerrar-sesion/", views.CerrarSesion.as_view(), name="cerrar_sesion"),
    path("usuarios/", views.usuarios, name="usuarios"),
    path("sedes/", views.sedes, name="sedes"),
]
