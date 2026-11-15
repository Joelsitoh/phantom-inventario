"""Formularios de ventas: solo revisan el formato; las reglas están en services.py."""

from django import forms

from core.forms import ConErroresMarcados
from core.validaciones import CANTIDAD_MAXIMA, MSJ_CANTIDAD

from .models import TipoDocumento


class FormularioAgregarProducto(ConErroresMarcados, forms.Form):
    """Bloque «Producto» de i_RegistrarVenta (pasos 3–4)."""

    texto = forms.CharField(
        label="Código o nombre", max_length=150,
        error_messages={"required": "Escanee el código o escriba parte del nombre."},
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "off", "autofocus": True,
                                      "placeholder": "Escanea el código o escribe parte del nombre"}),
    )
    cantidad = forms.IntegerField(
        label="Cantidad", min_value=1, max_value=CANTIDAD_MAXIMA, initial=1,
        error_messages={"min_value": "La cantidad debe ser mayor que cero.", "max_value": MSJ_CANTIDAD, "invalid": "Ingrese un número entero."},
        widget=forms.NumberInput(attrs={"class": "form-control", "min": "1", "step": "1", "inputmode": "numeric"}),
    )


class FormularioClienteVenta(ConErroresMarcados, forms.Form):
    """Bloque «Cliente» de i_RegistrarVenta (paso 5)."""

    tipo_documento = forms.ChoiceField(label="Tipo de documento", choices=TipoDocumento.choices,
                                       widget=forms.Select(attrs={"class": "form-select", "data-se-lleva": ""}))
    numero_documento = forms.CharField(label="N.° de documento", max_length=15, required=False,
                                       widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "off", "data-se-lleva": ""}))
    nombre = forms.CharField(label="Nombre o razón social", max_length=150, required=False,
                             widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "off", "data-se-lleva": ""}))
