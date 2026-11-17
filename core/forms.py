from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.db.models import Q

from .models import Sede, Usuario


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


def aplicar_estilo(formulario):
    """Pone las clases de Bootstrap a cada campo (mismo aspecto en todo el sistema, RNF05)."""
    for campo in formulario.fields.values():
        widget = campo.widget
        if isinstance(widget, (forms.Select, forms.SelectMultiple)):
            clase = "form-select"
        elif isinstance(widget, (forms.CheckboxInput, forms.RadioSelect)):
            clase = "form-check-input"
        else:
            clase = "form-control"
        widget.attrs["class"] = (widget.attrs.get("class", "") + " " + clase).strip()


class ConErroresMarcados:
    """Mezcla para formularios: el campo con error se pinta en rojo y lo anuncian los lectores de pantalla."""

    def add_error(self, field, error):
        super().add_error(field, error)
        for nombre in self.errors:
            if nombre in self.fields:
                attrs = self.fields[nombre].widget.attrs
                if "is-invalid" not in attrs.get("class", ""):
                    attrs["class"] = attrs.get("class", "") + " is-invalid"
                attrs["aria-invalid"] = "true"


class FormularioModelo(ConErroresMarcados, forms.ModelForm):
    """Base de los formularios de registro y modificación.

    El formulario revisa el FORMATO de cada dato (obligatorio, longitud, número mínimo).
    Las REGLAS DEL NEGOCIO (código repetido, categoría inactiva, sede obligatoria...) las
    revisa el servicio, que es la capa de control (PLAN_SISTEMA 1.1).
    """

    campos_anchos = ("descripcion", "direccion", "observaciones")  # ocupan toda la fila

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        aplicar_estilo(self)

    def _post_clean(self):
        # Django validaría aquí el modelo (únicos y CHECK) con mensajes técnicos. No lo hace:
        # esas reglas las verifica el servicio con mensajes claros (ej. CUS05 4.2) y, como
        # última barrera, la base de datos. El formulario no guarda nada: guarda el servicio.
        pass


def solo_activos_o_actual(consulta, actual_id):
    """Para listas desplegables: solo registros activos, más el que ya tenía el objeto (aunque esté inactivo)."""
    return consulta.filter(Q(activo=True) | Q(pk=actual_id)) if actual_id else consulta.filter(activo=True)


class FormularioSede(FormularioModelo):
    class Meta:
        model = Sede
        fields = ["codigo", "nombre", "direccion", "ciudad"]
        labels = {"codigo": "Código"}
        help_texts = {}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["codigo"].help_text = "Corto y en mayúsculas, ej. TRU." if not self.instance.pk else "El código no se cambia."
        self.fields["codigo"].disabled = bool(self.instance.pk)


class FormularioUsuario(FormularioModelo):
    """CUS02. La contraseña inicial se escribe al registrar; al modificar es opcional (para restablecerla)."""

    contrasena = forms.CharField(label="Contraseña inicial", strip=False,
                                 widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    confirmacion = forms.CharField(label="Repetir contraseña", strip=False,
                                   widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    campos_anchos = ()

    class Meta:
        model = Usuario
        fields = ["username", "first_name", "last_name", "dni", "email", "rol", "sede"]
        labels = {"username": "Nombre de usuario", "first_name": "Nombres", "last_name": "Apellidos",
                  "email": "Correo (opcional)", "dni": "DNI"}
        help_texts = {"username": "Uno por persona: inicial del nombre + primer apellido, sin tildes ni ñ (ej.: jmarinas para Joel Mariñas). Si ya existe, agregue la inicial del segundo apellido (jmarinasr). No se cambia después."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in ("first_name", "last_name"):
            self.fields[campo].required = True
        self.fields["dni"].widget.attrs.update({"inputmode": "numeric", "maxlength": "8"})
        self.fields["rol"].choices = [("", "Seleccione")] + list(self.fields["rol"].choices)[1:]
        actual = self.instance.sede_id if self.instance.pk else None
        self.fields["sede"].queryset = solo_activos_o_actual(Sede.objects.all(), actual)
        self.fields["sede"].empty_label = "Sin sede (Administrador o Compras)"
        self.fields["sede"].help_text = "Solo Vendedor y Almacenero trabajan en una sede. Administrador y Compras ven todas."
        # La pantalla desactiva la sede cuando el rol no la usa (static/js/phantom.js).
        self.fields["sede"].widget.attrs.update({"data-sede-segun-rol": "VENDEDOR,ALMACENERO",
                                                 "data-campo-rol": self["rol"].id_for_label})


class FormularioModificarUsuario(FormularioUsuario):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].disabled = True
        self.fields["username"].help_text = ""
        self.fields["contrasena"].required = False
        self.fields["confirmacion"].required = False
        self.fields["contrasena"].label = "Nueva contraseña (opcional)"
        self.fields["contrasena"].help_text = "Déjela vacía para no cambiarla."
