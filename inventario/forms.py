"""Formularios de la app inventario."""

from django import forms

from catalogo.models import Categoria


class FormularioConsultaStock(forms.Form):
    """CUS10: filtros de búsqueda (todos opcionales)."""

    texto = forms.CharField(
        label="Código o nombre", required=False, max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Ej. 7750000000017 o «Mario»",
                                      "autocomplete": "off", "type": "search"}),
    )
    categoria = forms.ModelChoiceField(
        label="Categoría", required=False, queryset=Categoria.objects.filter(activo=True), empty_label="Todas",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
