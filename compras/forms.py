"""Formularios de compras: solo revisan el formato; las reglas están en services.py."""

from decimal import Decimal

from django import forms

from core.forms import ConErroresMarcados, FormularioModelo
from core.models import Sede
from core.validaciones import CANTIDAD_MAXIMA, MONTO_MAXIMO, MSJ_CANTIDAD

from .models import EstadoOrden, Proveedor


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


class FormularioSolicitud(ConErroresMarcados, forms.Form):
    """CUS15: cantidad a pedir (el producto se elige antes)."""

    cantidad = forms.IntegerField(
        label="Cantidad a solicitar", min_value=1, max_value=CANTIDAD_MAXIMA,
        error_messages={"min_value": "La cantidad debe ser mayor que cero.", "max_value": MSJ_CANTIDAD, "invalid": "Ingrese un número entero."},
        widget=forms.NumberInput(attrs={"class": "form-control", "min": "1", "step": "1", "inputmode": "numeric"}),
    )


class FormularioEncabezadoOrden(ConErroresMarcados, forms.Form):
    """CUS16 paso 2: proveedor y sede de destino (solo activos)."""

    proveedor = forms.ModelChoiceField(label="Proveedor", queryset=Proveedor.objects.filter(activo=True),
                                       empty_label="Seleccione", widget=forms.Select(attrs={"class": "form-select"}),
                                       error_messages={"required": "Seleccione el proveedor."})
    sede = forms.ModelChoiceField(label="Sede de destino", queryset=Sede.objects.filter(activo=True),
                                  empty_label="Seleccione", widget=forms.Select(attrs={"class": "form-select"}),
                                  error_messages={"required": "Seleccione la sede de destino."})


class FormularioProductoOrden(ConErroresMarcados, forms.Form):
    """CUS16 bloque «Agregar producto directo»."""

    texto = forms.CharField(label="Código o nombre", max_length=150,
                            error_messages={"required": "Escriba el código o parte del nombre."},
                            widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "off",
                                                          "placeholder": "Código o parte del nombre"}))
    cantidad = forms.IntegerField(label="Cantidad", min_value=1, max_value=CANTIDAD_MAXIMA,
                                  error_messages={"min_value": "La cantidad debe ser mayor que cero.", "max_value": MSJ_CANTIDAD,
                                                  "invalid": "Ingrese un número entero."},
                                  widget=forms.NumberInput(attrs={"class": "form-control", "min": "1", "step": "1"}))
    costo = forms.DecimalField(label="Costo unitario (S/)", required=False, max_digits=10, decimal_places=2,
                               min_value=Decimal("0.01"), max_value=MONTO_MAXIMO,
                               error_messages={"min_value": "El costo unitario debe ser mayor que 0.",
                                               "max_value": "El costo unitario no puede ser mayor que S/ 99,999.99."},
                               help_text="Vacío = el costo registrado del producto.",
                               widget=forms.NumberInput(attrs={"class": "form-control", "min": "0.01", "step": "0.01"}))


class FormularioFiltroOrdenes(forms.Form):
    """CUS17: filtros del listado de órdenes (todos opcionales)."""

    texto = forms.CharField(label="N.° de orden o proveedor", required=False, max_length=100,
                            widget=forms.TextInput(attrs={"class": "form-control", "type": "search"}))
    estado = forms.ChoiceField(label="Estado", required=False, choices=[("", "Todos")] + list(EstadoOrden.choices),
                               widget=forms.Select(attrs={"class": "form-select"}))
    proveedor = forms.ModelChoiceField(label="Proveedor", required=False, queryset=Proveedor.objects.all(),
                                       empty_label="Todos", widget=forms.Select(attrs={"class": "form-select"}))
    sede = forms.ModelChoiceField(label="Sede de destino", required=False, queryset=Sede.objects.all(),
                                  empty_label="Todas", widget=forms.Select(attrs={"class": "form-select"}))


class FormularioRecepcion(ConErroresMarcados, forms.Form):
    """CUS19 paso 5: datos de la guía (las cantidades de cada producto van en la tabla)."""

    guia_remision = forms.CharField(label="N.° de guía de remisión", max_length=30, required=False,
                                    widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "off",
                                                                  "placeholder": "Ej. T001-000123"}))
    observaciones = forms.CharField(label="Observaciones (opcional)", required=False,
                                    widget=forms.Textarea(attrs={"class": "form-control", "rows": 2,
                                                                 "placeholder": "Ej. caja con golpe, falta 1 unidad"}))
