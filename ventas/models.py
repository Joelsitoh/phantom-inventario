"""Modelos de la app ventas: e_Cliente, e_ComprobanteVenta y su detalle (PLAN_SISTEMA sección 4).

No se calcula IGV ni hay boleta/factura: la facturación SUNAT está fuera del alcance.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from catalogo.models import Producto
from core.models import DocumentoNumerado, Sede


class TipoDocumento(models.TextChoices):
    DNI = "DNI", "DNI"
    RUC = "RUC", "RUC"
    CE = "CE", "Carné de extranjería"


class Cliente(models.Model):
    tipo_documento = models.CharField("tipo de documento", max_length=3, choices=TipoDocumento.choices)
    numero_documento = models.CharField("número de documento", max_length=15)
    nombre = models.CharField("nombre o razón social", max_length=150)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "cliente"
        verbose_name_plural = "clientes"
        constraints = [
            models.UniqueConstraint(fields=["tipo_documento", "numero_documento"], name="cliente_documento_unico"),
            models.CheckConstraint(condition=Q(tipo_documento__in=TipoDocumento.values), name="cliente_tipo_documento_valido"),
        ]

    def __str__(self):
        return f"{self.nombre} ({self.tipo_documento} {self.numero_documento})"


class ComprobanteVenta(DocumentoNumerado):
    PREFIJO = "CV"

    fecha = models.DateTimeField(auto_now_add=True)
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name="comprobantes")
    vendedor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ventas")
    sede = models.ForeignKey(Sede, on_delete=models.PROTECT, related_name="ventas")
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        ordering = ["-fecha", "-id"]
        verbose_name = "comprobante de venta"
        verbose_name_plural = "comprobantes de venta"
        constraints = [
            models.CheckConstraint(condition=Q(total__gte=0), name="comprobante_total_no_negativo"),
        ]


class DetalleComprobante(models.Model):
    comprobante = models.ForeignKey(ComprobanteVenta, on_delete=models.CASCADE, related_name="detalles")
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name="detalles_venta")
    cantidad = models.IntegerField()
    precio_unitario = models.DecimalField("precio unitario", max_digits=10, decimal_places=2)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "detalle de comprobante"
        verbose_name_plural = "detalles de comprobante"
        constraints = [
            models.CheckConstraint(condition=Q(cantidad__gt=0), name="detallecomprobante_cantidad_mayor_0"),
            models.CheckConstraint(condition=Q(precio_unitario__gt=0), name="detallecomprobante_precio_mayor_0"),
            models.UniqueConstraint(fields=["comprobante", "producto"], name="detallecomprobante_unico_producto"),
        ]

    def __str__(self):
        return f"{self.producto.codigo} x{self.cantidad}"
