"""Formularios de compras: solo revisan el formato; las reglas están en services.py."""

from core.forms import FormularioModelo

from .models import Proveedor


class FormularioProveedor(FormularioModelo):
    """CUS09."""

    class Meta:
        model = Proveedor
        fields = ["ruc", "razon_social", "direccion", "telefono", "correo", "contacto"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["ruc"].widget.attrs.update({"inputmode": "numeric", "maxlength": "11"})
        self.fields["ruc"].disabled = bool(self.instance.pk)
        self.fields["ruc"].help_text = "El RUC no se cambia." if self.instance.pk else "11 dígitos."
