"""Servicios de la app core (capa de control: las reglas del negocio van aquí, no en las vistas)."""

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
