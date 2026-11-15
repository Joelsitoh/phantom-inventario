"""Servicios de la app core (capa de control: las reglas del negocio van aquí, no en las vistas).

i_Principal, CUS02 Gestionar usuarios y CUS03 Gestionar sedes.
"""

import re

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q

from .errores import DatosNoValidos, ErrorDeNegocio
from .models import ROLES_CON_SEDE, Rol, Sede, Usuario
from .permisos import opciones_de_menu


def datos_pantalla_principal(usuario):
    """i_Principal: saludo, rol, sede y accesos del rol (CUS01, RF03, RN14)."""
    sede = "Todas las sedes" if usuario.ve_todas_las_sedes else usuario.sede.nombre
    accesos = [
        (grupo, [o for o in opciones if o["nombre_url"] != "core:principal"])
        for grupo, opciones in opciones_de_menu(usuario)
    ]
    return {
        "nombre": usuario.first_name or usuario.username,
        "rol": usuario.get_rol_display(),
        "sede": sede,
        "accesos": [(grupo, opciones) for grupo, opciones in accesos if opciones],
    }


def filtrar_por_estado(consulta, estado, campo="activo"):
    """Filtro común de los listados: «todos», «activos» o «inactivos»."""
    if estado == "activos":
        return consulta.filter(**{campo: True})
    if estado == "inactivos":
        return consulta.filter(**{campo: False})
    return consulta


# ---------------------------------------------------------------------------
# CUS03 Gestionar sedes
# ---------------------------------------------------------------------------

def listar_sedes(texto="", estado="todos"):
    sedes = Sede.objects.all()
    if texto:
        sedes = sedes.filter(Q(codigo__unaccent__icontains=texto) | Q(nombre__unaccent__icontains=texto) | Q(ciudad__unaccent__icontains=texto))
    return filtrar_por_estado(sedes, estado)


def _validar_datos_sede(datos):
    for campo, nombre in (("nombre", "el nombre"), ("direccion", "la dirección"), ("ciudad", "la ciudad")):
        if not (datos.get(campo) or "").strip():
            raise DatosNoValidos(f"Ingrese {nombre}.", campo=campo)


def registrar_sede(datos, usuario):
    """RNF12: una sede nueva es un dato, no requiere tocar el código. Nace con stock 0 de todos los productos."""
    from inventario.services import asegurar_existencias_de_sede  # import aquí: inventario depende de core

    codigo = (datos.get("codigo") or "").strip().upper()
    if not codigo:
        raise DatosNoValidos("Ingrese el código.", campo="codigo")
    _validar_datos_sede(datos)
    if Sede.objects.filter(codigo__iexact=codigo).exists():
        raise DatosNoValidos("Ya existe una sede con ese código.", campo="codigo")
    try:
        with transaction.atomic():
            sede = Sede.objects.create(codigo=codigo, nombre=datos["nombre"].strip(),
                                       direccion=datos["direccion"].strip(), ciudad=datos["ciudad"].strip(), activo=True)
            asegurar_existencias_de_sede(sede)
    except IntegrityError:
        raise DatosNoValidos("Ya existe una sede con ese código.", campo="codigo")
    return sede


def modificar_sede(sede, datos, usuario):
    """El código no se cambia (identifica a la sede en los documentos)."""
    _validar_datos_sede(datos)
    sede.nombre = datos["nombre"].strip()
    sede.direccion = datos["direccion"].strip()
    sede.ciudad = datos["ciudad"].strip()
    sede.save(update_fields=["nombre", "direccion", "ciudad"])
    return sede


def cambiar_estado_sede(sede, activo, usuario):
    """Regla: no se desactiva una sede que todavía tiene vendedores o almaceneros activos asignados."""
    if not activo and sede.usuarios.filter(is_active=True, rol__in=ROLES_CON_SEDE).exists():
        raise ErrorDeNegocio(
            f"No se puede desactivar {sede}: tiene vendedores o almaceneros activos. Reasígnelos o desactívelos primero."
        )
    sede.activo = activo
    sede.save(update_fields=["activo"])
    return sede


# ---------------------------------------------------------------------------
# CUS02 Gestionar usuarios
# ---------------------------------------------------------------------------

def listar_usuarios(texto="", estado="todos"):
    usuarios = Usuario.objects.select_related("sede")
    if texto:
        usuarios = usuarios.filter(Q(username__unaccent__icontains=texto) | Q(first_name__unaccent__icontains=texto)
                                   | Q(last_name__unaccent__icontains=texto) | Q(dni__unaccent__icontains=texto))
    return filtrar_por_estado(usuarios, estado, campo="is_active")


def _validar_datos_usuario(datos, actual=None):
    for campo, nombre in (("first_name", "los nombres"), ("last_name", "los apellidos")):
        if not (datos.get(campo) or "").strip():
            raise DatosNoValidos(f"Ingrese {nombre}.", campo=campo)
    dni = (datos.get("dni") or "").strip()
    if not (len(dni) == 8 and dni.isdigit()):
        raise DatosNoValidos("El DNI debe tener 8 dígitos.", campo="dni")
    repetido = Usuario.objects.filter(dni=dni)
    if actual is not None:
        repetido = repetido.exclude(pk=actual.pk)
    if repetido.exists():
        raise DatosNoValidos("Ya existe un usuario con ese DNI.", campo="dni")
    rol, sede = datos.get("rol"), datos.get("sede")
    if rol not in Rol.values:
        raise DatosNoValidos("Seleccione un rol.", campo="rol")
    if rol in ROLES_CON_SEDE:  # RN14
        if sede is None:
            raise DatosNoValidos("La sede es obligatoria para Vendedor y Almacenero.", campo="sede")
        if not sede.activo and (actual is None or actual.sede_id != sede.pk):
            raise DatosNoValidos("La sede seleccionada está inactiva.", campo="sede")
        return dni, sede
    if sede is not None:  # Administrador y Compras trabajan con todas las sedes: no llevan sede
        raise DatosNoValidos(f"{Rol(rol).label} no lleva sede porque trabaja con todas. Deje «Sin sede».",
                             campo="sede")
    return dni, None


def _validar_contrasena(contrasena, confirmacion, usuario, campo="contrasena"):
    if contrasena != confirmacion:
        raise DatosNoValidos("Las contraseñas no coinciden.", campo="confirmacion")
    try:
        validate_password(contrasena, user=usuario)   # RNF01: reglas de contraseña segura de Django
    except ValidationError as error:
        raise DatosNoValidos(" ".join(error.messages), campo=campo)


def registrar_usuario(datos, usuario_actual):
    """CUS02: registra al usuario con una contraseña inicial (se guarda cifrada, RNF01)."""
    username = (datos.get("username") or "").strip().lower()
    if not username:
        raise DatosNoValidos("Ingrese el nombre de usuario.", campo="username")
    if not re.fullmatch(r"[a-z0-9.]{3,30}", username):   # uno por persona: inicial del nombre + primer apellido
        raise DatosNoValidos("Use de 3 a 30 letras sin tildes, números o punto, sin espacios. Ej.: asalazar.",
                             campo="username")
    if Usuario.objects.filter(username__iexact=username).exists():
        raise DatosNoValidos("Ese nombre de usuario ya existe.", campo="username")
    dni, sede = _validar_datos_usuario(datos)
    nuevo = Usuario(username=username, first_name=datos["first_name"].strip(), last_name=datos["last_name"].strip(),
                    email=(datos.get("email") or "").strip(), dni=dni, rol=datos["rol"], sede=sede, is_active=True)
    _validar_contrasena(datos.get("contrasena") or "", datos.get("confirmacion") or "", nuevo)
    nuevo.set_password(datos["contrasena"])
    try:
        with transaction.atomic():
            nuevo.save()
    except IntegrityError:
        raise DatosNoValidos("Ese nombre de usuario o DNI ya existe.", campo="username")
    return nuevo


def modificar_usuario(usuario, datos, usuario_actual):
    """El nombre de usuario no se cambia. La contraseña solo cambia si se escribe una nueva."""
    dni, sede = _validar_datos_usuario(datos, actual=usuario)
    if usuario.pk == usuario_actual.pk and datos["rol"] != Rol.ADMINISTRADOR:
        raise DatosNoValidos("No puede quitarse a sí mismo el rol de Administrador.", campo="rol")
    nueva = datos.get("contrasena") or ""
    if nueva:
        _validar_contrasena(nueva, datos.get("confirmacion") or "", usuario)
        usuario.set_password(nueva)
    usuario.first_name = datos["first_name"].strip()
    usuario.last_name = datos["last_name"].strip()
    usuario.email = (datos.get("email") or "").strip()
    usuario.dni, usuario.rol, usuario.sede = dni, datos["rol"], sede
    usuario.save()
    return usuario


def cambiar_estado_usuario(usuario, activo, usuario_actual):
    """Un usuario desactivado ya no puede iniciar sesión (CUS01). Nadie se desactiva a sí mismo."""
    if not activo and usuario.pk == usuario_actual.pk:
        raise ErrorDeNegocio("No puede desactivar su propio usuario.")
    usuario.is_active = activo
    usuario.save(update_fields=["is_active"])
    return usuario
