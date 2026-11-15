"""Formularios de la app inventario."""

from django import forms

from catalogo.models import Categoria
from core.forms import ConErroresMarcados
from core.validaciones import CANTIDAD_MAXIMA, MSJ_CANTIDAD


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


class FormularioBuscarProducto(forms.Form):
    """Paso «ingresar producto» de CUS20 (y luego de venta y transferencia)."""

    texto = forms.CharField(
        label="Producto (código o nombre)", max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Escanea el código o escribe parte del nombre",
                                      "autocomplete": "off", "autofocus": True}),
    )


class FormularioAjuste(ConErroresMarcados, forms.Form):
    """i_AjusteInventario (CUS20): solo revisa el formato; las reglas están en registrar_ajuste()."""

    tipo = forms.ChoiceField(label="Tipo de ajuste", widget=forms.RadioSelect)
    cantidad = forms.IntegerField(
        label="Cantidad", min_value=1, max_value=CANTIDAD_MAXIMA,
        error_messages={"min_value": "La cantidad debe ser mayor que cero.", "max_value": MSJ_CANTIDAD, "invalid": "Ingrese un número entero."},
        widget=forms.NumberInput(attrs={"class": "form-control", "min": "1", "step": "1", "inputmode": "numeric"}),
    )
    motivo = forms.ChoiceField(label="Motivo", widget=forms.Select(attrs={"class": "form-select"}))

    def __init__(self, *args, **kwargs):
        from .models import MotivoAjuste
        from .services import TIPOS_DE_AJUSTE
        super().__init__(*args, **kwargs)
        self.fields["tipo"].choices = list(TIPOS_DE_AJUSTE.items())
        self.fields["motivo"].choices = [("", "Seleccione")] + list(MotivoAjuste.choices)


class FormularioMovimientos(ConErroresMarcados, forms.Form):
    """Filtros de CUS23 (todos opcionales)."""

    texto = forms.CharField(label="Producto o documento", required=False, max_length=150,
                            widget=forms.TextInput(attrs={"class": "form-control", "type": "search",
                                                          "placeholder": "Código, nombre o N.° de documento"}))
    sede = forms.ModelChoiceField(label="Sede", required=False, queryset=None, empty_label="Todas",
                                  widget=forms.Select(attrs={"class": "form-select"}))
    tipo = forms.ChoiceField(label="Tipo", required=False, widget=forms.Select(attrs={"class": "form-select"}))
    desde = forms.DateField(label="Desde", required=False,
                            widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}, format="%Y-%m-%d"))
    hasta = forms.DateField(label="Hasta", required=False,
                            widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}, format="%Y-%m-%d"))

    def __init__(self, *args, usuario=None, **kwargs):
        from core.models import Sede
        from .models import TipoMovimiento
        super().__init__(*args, **kwargs)
        self.fields["sede"].queryset = Sede.objects.all()
        self.fields["tipo"].choices = [("", "Todos")] + list(TipoMovimiento.choices)
        if usuario is not None and not usuario.ve_todas_las_sedes:
            del self.fields["sede"]   # el almacenero solo ve su sede: no hay filtro de sede


class FormularioProductoTransferencia(ConErroresMarcados, forms.Form):
    """Bloque «Producto» de i_RegistrarTransferencia (pasos 3–4)."""

    texto = forms.CharField(label="Código o nombre", max_length=150,
                            error_messages={"required": "Escanee el código o escriba parte del nombre."},
                            widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "off", "autofocus": True,
                                                          "placeholder": "Escanea el código o escribe parte del nombre"}))
    cantidad = forms.IntegerField(label="Cantidad", min_value=1, max_value=CANTIDAD_MAXIMA, initial=1,
                                  error_messages={"min_value": "La cantidad debe ser mayor que cero.", "max_value": MSJ_CANTIDAD,
                                                  "invalid": "Ingrese un número entero."},
                                  widget=forms.NumberInput(attrs={"class": "form-control", "min": "1", "step": "1"}))


class FormularioEnvio(ConErroresMarcados, forms.Form):
    """Paso 2 / 7: sede de destino (activa y distinta a la de origen)."""

    sede_destino = forms.ModelChoiceField(label="Sede de destino", queryset=None, empty_label="Seleccione",
                                          required=False, widget=forms.Select(attrs={"class": "form-select"}))

    def __init__(self, *args, sede_origen=None, **kwargs):
        from .services import obtener_sedes_destino
        super().__init__(*args, **kwargs)
        self.fields["sede_destino"].queryset = obtener_sedes_destino(sede_origen)

