"""Formularios del catálogo: solo revisan el formato; las reglas están en services.py."""

from decimal import Decimal

from django import forms

from core.forms import FormularioModelo, solo_activos_o_actual
from core.validaciones import CANTIDAD_MAXIMA, MONTO_MAXIMO, MSJ_MONTO

from .models import Categoria, Producto


class FormularioCategoria(FormularioModelo):
    class Meta:
        model = Categoria
        fields = ["nombre", "descripcion"]
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 3})}


class FormularioProducto(FormularioModelo):
    """i_RegistrarProducto (CUS05)."""

    precio_venta = forms.DecimalField(
        label="Precio de venta (S/)", max_digits=10, decimal_places=2, min_value=Decimal("0.01"), max_value=MONTO_MAXIMO,
        error_messages={"min_value": "El precio de venta debe ser mayor que 0.", "max_value": MSJ_MONTO},
    )
    costo = forms.DecimalField(
        label="Costo (S/)", max_digits=10, decimal_places=2, min_value=Decimal("0"), max_value=MONTO_MAXIMO,
        error_messages={"min_value": "El costo no puede ser negativo.", "max_value": MSJ_MONTO},
    )
    stock_minimo = forms.IntegerField(
        label="Stock mínimo", min_value=0, max_value=CANTIDAD_MAXIMA,
        error_messages={"min_value": "El stock mínimo no puede ser negativo.",
                        "max_value": f"El stock mínimo no puede ser mayor que {CANTIDAD_MAXIMA}."},
        help_text="Cuando el stock de una sede llegue a este número, se mostrará la alerta.",
    )

    class Meta:
        model = Producto
        fields = ["codigo", "nombre", "descripcion", "categoria", "plataforma", "marca",
                  "precio_venta", "costo", "stock_minimo"]
        labels = {"codigo": "Código de barras"}
        help_texts = {"codigo": ""}
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        actual = self.instance.categoria_id if self.instance.pk else None
        self.fields["categoria"].queryset = solo_activos_o_actual(Categoria.objects.all(), actual)
        self.fields["categoria"].empty_label = "Seleccione"
        self.fields["plataforma"].choices = [("", "Seleccione")] + list(self.fields["plataforma"].choices)[1:]
        self.fields["codigo"].widget.attrs.update({"autocomplete": "off", "inputmode": "numeric"})


class FormularioModificarProducto(FormularioProducto):
    """CUS07: igual que el registro, pero el código no se puede cambiar."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["codigo"].disabled = True
        self.fields["codigo"].help_text = "El código no se cambia."
