from django import forms
from django.contrib.auth.forms import AuthenticationForm


class FormularioInicioSesion(AuthenticationForm):
    """CUS01 Iniciar sesión. Django rechaza los usuarios desactivados (is_active = False)."""

    username = forms.CharField(
        label="Usuario", max_length=150,
        widget=forms.TextInput(attrs={"autofocus": True, "class": "form-control", "autocomplete": "username"}),
    )
    password = forms.CharField(
        label="Contraseña", strip=False,
        widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "current-password"}),
    )
    error_messages = {
        "invalid_login": "Usuario o contraseña incorrectos, o el usuario está desactivado.",
        "inactive": "El usuario está desactivado.",
    }
