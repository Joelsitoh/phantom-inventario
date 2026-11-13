"""Vistas de core: solo reciben la petición, llaman al servicio y muestran la pantalla."""

from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from . import services
from .forms import FormularioInicioSesion, FormularioModificarUsuario, FormularioSede, FormularioUsuario
from .mantenimiento import Columna, Mantenimiento, vista_cambiar_estado, vista_formulario, vista_lista
from .models import Sede, Usuario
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


USUARIOS = Mantenimiento(
    titulo="Usuarios", singular="usuario", femenino=False, caso="CUS02",
    descripcion="Cuentas de acceso. Un usuario desactivado ya no puede iniciar sesión; nunca se elimina.",
    urls={"lista": "core:usuarios", "nuevo": "core:usuario_nuevo",
          "modificar": "core:usuario_modificar", "estado": "core:usuario_estado"},
    formulario_registro=FormularioUsuario, formulario_modificacion=FormularioModificarUsuario,
    titulo_registro="Nuevo usuario", titulo_modificacion="Modificar usuario",
    secciones=[("Datos personales", ["first_name", "last_name", "dni", "email"]),
               ("Acceso al sistema", ["username", "rol", "sede", "contrasena", "confirmacion"])],
    columnas=[Columna("Usuario", lambda u: u.username, "celda-codigo"),
              Columna("Nombre", lambda u: u.get_full_name(), "celda-principal"),
              Columna("DNI", lambda u: u.dni),
              Columna("Rol", lambda u: u.get_rol_display()),
              Columna("Sede", lambda u: u.sede or "Todas")],
    listar=services.listar_usuarios, registrar=services.registrar_usuario,
    modificar=services.modificar_usuario, cambiar_estado=services.cambiar_estado_usuario,
    texto_busqueda="Usuario, nombre o DNI", esta_activo=lambda u: u.is_active,
)

SEDES = Mantenimiento(
    titulo="Sedes", singular="sede", femenino=True, caso="CUS03",
    descripcion="Tiendas de la cadena. Una sede nueva nace con stock 0 de todos los productos (RNF12).",
    urls={"lista": "core:sedes", "nuevo": "core:sede_nueva",
          "modificar": "core:sede_modificar", "estado": "core:sede_estado"},
    formulario_registro=FormularioSede, formulario_modificacion=FormularioSede,
    titulo_registro="Nueva sede", titulo_modificacion="Modificar sede",
    columnas=[Columna("Código", lambda s: s.codigo, "celda-codigo"),
              Columna("Nombre", lambda s: s.nombre, "celda-principal"),
              Columna("Ciudad", lambda s: s.ciudad),
              Columna("Dirección", lambda s: s.direccion, "texto-tenue")],
    listar=services.listar_sedes, registrar=services.registrar_sede,
    modificar=services.modificar_sede, cambiar_estado=services.cambiar_estado_sede,
    texto_busqueda="Código, nombre o ciudad",
)


# --- CUS02 Gestionar usuarios ---
@rol_requerido(ADMIN)
def usuarios(request):
    return vista_lista(request, USUARIOS)


@rol_requerido(ADMIN)
def usuario_nuevo(request):
    return vista_formulario(request, USUARIOS)


@rol_requerido(ADMIN)
def usuario_modificar(request, pk):
    return vista_formulario(request, USUARIOS, get_object_or_404(Usuario, pk=pk))


@rol_requerido(ADMIN)
@require_POST
def usuario_estado(request, pk):
    return vista_cambiar_estado(request, USUARIOS, get_object_or_404(Usuario, pk=pk))


# --- CUS03 Gestionar sedes ---
@rol_requerido(ADMIN)
def sedes(request):
    return vista_lista(request, SEDES)


@rol_requerido(ADMIN)
def sede_nueva(request):
    return vista_formulario(request, SEDES)


@rol_requerido(ADMIN)
def sede_modificar(request, pk):
    return vista_formulario(request, SEDES, get_object_or_404(Sede, pk=pk))


@rol_requerido(ADMIN)
@require_POST
def sede_estado(request, pk):
    return vista_cambiar_estado(request, SEDES, get_object_or_404(Sede, pk=pk))
