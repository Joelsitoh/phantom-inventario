from .permisos import opciones_de_menu


def menu(request):
    """Pone en todas las pantallas el menú del rol del usuario (templates/menu.html)."""
    usuario = getattr(request, "user", None)
    return {"menu": opciones_de_menu(usuario) if usuario else []}
