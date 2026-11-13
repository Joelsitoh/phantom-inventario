"""Formularios de reportes: solo revisan el formato; las reglas están en services.py."""

from django import forms

from core.forms import ConErroresMarcados


class FormularioReporte(ConErroresMarcados, forms.Form):
    """i_Reportes (CUS24 paso 2–3): tipo de reporte y sede («Todas» o una)."""

    tipo = forms.ChoiceField(label="Tipo de reporte", widget=forms.RadioSelect,
                             error_messages={"required": "Seleccione el tipo de reporte.",
                                             "invalid_choice": "Seleccione el tipo de reporte."})
    sede = forms.ModelChoiceField(label="Sede", required=False, queryset=None, empty_label="Todas las sedes",
                                  widget=forms.Select(attrs={"class": "form-select"}))

    def __init__(self, *args, **kwargs):
        from .services import TIPOS, obtener_sedes
        super().__init__(*args, **kwargs)
        self.fields["tipo"].choices = list(TIPOS.items())
        self.fields["sede"].queryset = obtener_sedes()
