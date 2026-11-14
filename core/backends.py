"""Inicio de sesión (CUS01): el nombre de usuario no distingue mayúsculas; la contraseña sí."""

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class BackendUsuarioSinMayusculas(ModelBackend):
    """«Admin», «ADMIN» y «admin» son el mismo usuario (no puede haber dos que solo difieran en mayúsculas)."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username:
            existente = (get_user_model()._default_manager
                         .filter(username__iexact=username.strip()).values_list("username", flat=True).first())
            if existente:
                username = existente
        return super().authenticate(request, username=username, password=password, **kwargs)
