"""Vistas de core: solo reciben la petición, llaman al servicio y muestran la pantalla."""

from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.shortcuts import render

from .forms import FormularioInicioSesion
from .permisos import ADMIN, TODOS, rol_requerido
from .services import datos_pantalla_principal


class IniciarSesion(auth_views.LoginView):
    """CUS01 Iniciar sesión. Es la única pantalla que no exige sesión (LoginView ya viene marcada así)."""

    template_name = "core/iniciar_sesion.html"
    authentication_form = FormularioInicioSesion
    redirect_authenticated_user = True


class CerrarSesion(auth_views.LogoutView):
    """CUS01 Cerrar sesión (botón del menú; se envía por POST)."""

    def post(self, request, *args, **kwargs):
        respuesta = super().post(request, *args, **kwargs)
        messages.success(request, "Sesión cerrada correctamente.")
        return respuesta


@rol_requerido(*TODOS)
def principal(request):
    """i_Principal."""
    return render(request, "core/principal.html", datos_pantalla_principal(request.user))


def pagina_en_construccion(request, titulo, casos, etapa):
    """Pantalla provisional de una opción del menú que se construye en una etapa posterior.
    La vista que la llama ya tiene su @rol_requerido definitivo."""
    return render(request, "core/en_construccion.html", {"titulo": titulo, "casos": casos, "etapa": etapa})


@rol_requerido(ADMIN)
def usuarios(request):  # CUS02 – se construye en E4
    return pagina_en_construccion(request, "Usuarios", "CUS02", "E4")


@rol_requerido(ADMIN)
def sedes(request):  # CUS03 – se construye en E4
    return pagina_en_construccion(request, "Sedes", "CUS03", "E4")
