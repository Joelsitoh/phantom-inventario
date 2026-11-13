"""Modelos de la app compras (PLAN_SISTEMA sección 4):
e_Proveedor, e_SolicitudReposicion, e_OrdenCompra (+ detalle) y e_NotaRecepcion (+ detalle).
"""

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import F, Q

from catalogo.models import Producto
from core.models import DocumentoNumerado, Sede


class Proveedor(models.Model):
    ruc = models.CharField(
        "RUC", max_length=11, unique=True,
        validators=[RegexValidator(r"^\d{11}$", "El RUC debe tener 11 dígitos.")],
    )
    razon_social = models.CharField("razón social", max_length=150)
    direccion = models.CharField("dirección", max_length=200, blank=True)
    telefono = models.CharField("teléfono", max_length=20, blank=True)
    correo = models.EmailField(blank=True)
    contacto = models.CharField("persona de contacto", max_length=100, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["razon_social"]
        verbose_name = "proveedor"
        verbose_name_plural = "proveedores"
        constraints = [
            models.CheckConstraint(condition=Q(ruc__regex=r"^[0-9]{11}$"), name="proveedor_ruc_11_digitos"),
        ]

    def __str__(self):
        return f"{self.razon_social} ({self.ruc})"


class EstadoOrden(models.TextChoices):
    EMITIDA = "EMITIDA", "Emitida"
    RECIBIDA_PARCIALMENTE = "RECIBIDA_PARCIALMENTE", "Recibida parcialmente"
    RECIBIDA = "RECIBIDA", "Recibida"
    ANULADA = "ANULADA", "Anulada"


class OrdenCompra(DocumentoNumerado):
    PREFIJO = "OC"

    fecha = models.DateTimeField(auto_now_add=True)
    proveedor = models.ForeignKey(Proveedor, on_delete=models.PROTECT, related_name="ordenes")
    sede_destino = models.ForeignKey(Sede, on_delete=models.PROTECT, related_name="ordenes_compra", verbose_name="sede de destino")
    encargado = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ordenes_compra")
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    estado = models.CharField(max_length=25, choices=EstadoOrden.choices, default=EstadoOrden.EMITIDA)

    class Meta:
        ordering = ["-fecha", "-id"]
        verbose_name = "orden de compra"
        verbose_name_plural = "órdenes de compra"
        constraints = [
            models.CheckConstraint(condition=Q(estado__in=EstadoOrden.values), name="orden_estado_valido"),
            models.CheckConstraint(condition=Q(total__gte=0), name="orden_total_no_negativo"),
        ]


class DetalleOrdenCompra(models.Model):
    orden = models.ForeignKey(OrdenCompra, on_delete=models.CASCADE, related_name="detalles")
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name="detalles_orden")
    cantidad = models.IntegerField()
    costo_unitario = models.DecimalField("costo unitario", max_digits=10, decimal_places=2)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    cantidad_recibida = models.IntegerField("cantidad recibida", default=0)

    class Meta:
        verbose_name = "detalle de orden de compra"
        verbose_name_plural = "detalles de orden de compra"
        constraints = [
            models.CheckConstraint(condition=Q(cantidad__gt=0), name="detalleorden_cantidad_mayor_0"),
            models.CheckConstraint(condition=Q(costo_unitario__gt=0), name="detalleorden_costo_mayor_0"),
            models.CheckConstraint(
                condition=Q(cantidad_recibida__gte=0) & Q(cantidad_recibida__lte=F("cantidad")),
                name="detalleorden_recibida_entre_0_y_cantidad",
            ),
            models.UniqueConstraint(fields=["orden", "producto"], name="detalleorden_unico_producto"),
        ]

    @property
    def pendiente(self):
        return self.cantidad - self.cantidad_recibida

    def __str__(self):
        return f"{self.producto.codigo} x{self.cantidad}"


class EstadoSolicitud(models.TextChoices):
    PENDIENTE = "PENDIENTE", "Pendiente"
    ATENDIDA = "ATENDIDA", "Atendida"


class SolicitudReposicion(DocumentoNumerado):
    PREFIJO = "SR"

    fecha = models.DateTimeField(auto_now_add=True)
    sede = models.ForeignKey(Sede, on_delete=models.PROTECT, related_name="solicitudes_reposicion")
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name="solicitudes_reposicion")
    cantidad_solicitada = models.IntegerField("cantidad solicitada")
    solicitante = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="solicitudes_reposicion")
    estado = models.CharField(max_length=10, choices=EstadoSolicitud.choices, default=EstadoSolicitud.PENDIENTE)
    orden_compra = models.ForeignKey(
        OrdenCompra, on_delete=models.PROTECT, null=True, blank=True,
        related_name="solicitudes", verbose_name="orden de compra",
    )

    class Meta:
        ordering = ["-fecha", "-id"]
        verbose_name = "solicitud de reposición"
        verbose_name_plural = "solicitudes de reposición"
        constraints = [
            models.CheckConstraint(condition=Q(cantidad_solicitada__gt=0), name="solicitud_cantidad_mayor_0"),
            models.CheckConstraint(condition=Q(estado__in=EstadoSolicitud.values), name="solicitud_estado_valido"),
            # Pendiente = sin orden; Atendida = enlazada a la orden que la atendió.
            models.CheckConstraint(
                condition=Q(estado=EstadoSolicitud.PENDIENTE, orden_compra__isnull=True)
                | Q(estado=EstadoSolicitud.ATENDIDA, orden_compra__isnull=False),
                name="solicitud_orden_segun_estado",
            ),
        ]


class NotaRecepcion(DocumentoNumerado):
    PREFIJO = "NR"

    fecha = models.DateTimeField(auto_now_add=True)
    orden_compra = models.ForeignKey(OrdenCompra, on_delete=models.PROTECT, related_name="notas_recepcion", verbose_name="orden de compra")
    guia_remision = models.CharField("N.° de guía de remisión", max_length=30)
    observaciones = models.TextField(blank=True)
    almacenero = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="notas_recepcion")

    class Meta:
        ordering = ["-fecha", "-id"]
        verbose_name = "nota de recepción"
        verbose_name_plural = "notas de recepción"


class DetalleNotaRecepcion(models.Model):
    nota = models.ForeignKey(NotaRecepcion, on_delete=models.CASCADE, related_name="detalles")
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name="detalles_recepcion")
    cantidad_recibida = models.IntegerField("cantidad recibida")

    class Meta:
        verbose_name = "detalle de nota de recepción"
        verbose_name_plural = "detalles de nota de recepción"
        constraints = [
            models.CheckConstraint(condition=Q(cantidad_recibida__gt=0), name="detallenota_cantidad_mayor_0"),
            models.UniqueConstraint(fields=["nota", "producto"], name="detallenota_unico_producto"),
        ]

    def __str__(self):
        return f"{self.producto.codigo} x{self.cantidad_recibida}"
