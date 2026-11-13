from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.principal, name="principal"),
    path("iniciar-sesion/", views.IniciarSesion.as_view(), name="iniciar_sesion"),
    path("cerrar-sesion/", views.CerrarSesion.as_view(), name="cerrar_sesion"),
    path("usuarios/", views.usuarios, name="usuarios"),
    path("usuarios/nuevo/", views.usuario_nuevo, name="usuario_nuevo"),
    path("usuarios/<int:pk>/modificar/", views.usuario_modificar, name="usuario_modificar"),
    path("usuarios/<int:pk>/estado/", views.usuario_estado, name="usuario_estado"),
    path("sedes/", views.sedes, name="sedes"),
    path("sedes/nueva/", views.sede_nueva, name="sede_nueva"),
    path("sedes/<int:pk>/modificar/", views.sede_modificar, name="sede_modificar"),
    path("sedes/<int:pk>/estado/", views.sede_estado, name="sede_estado"),
]
