"""Modelos de la app inventario (PLAN_SISTEMA sección 4).

- ProductoSede: tabla de diseño = la relación Producto–Sede del dominio con su atributo stock (README 6.1).
- MovimientoInventario: historial; no se modifica ni se elimina (RN06).
- Transferencia y DetalleTransferencia.

OJO: el stock SOLO se modifica en inventario.services.actualizar_stock() (se construye en E3).
"""

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from catalogo.models import Producto
from core.errores import ErrorDeNegocio
from core.models import DocumentoNumerado, Sede


class ProductoSede(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name="existencias")
    sede = models.ForeignKey(Sede, on_delete=models.PROTECT, related_name="existencias")
    stock = models.IntegerField(default=0)

    class Meta:
        verbose_name = "stock por sede"
        verbose_name_plural = "stock por sede"
        constraints = [
            models.UniqueConstraint(fields=["producto", "sede"], name="productosede_unico_producto_sede"),
            models.CheckConstraint(condition=Q(stock__gte=0), name="productosede_stock_no_negativo"),  # RN03
        ]

    def __str__(self):
        return f"{self.producto.codigo} en {self.sede}: {self.stock}"


class TipoMovimiento(models.TextChoices):
    ENTRADA_COMPRA = "ENTRADA_COMPRA", "Entrada por compra"
    SALIDA_VENTA = "SALIDA_VENTA", "Salida por venta"
    AJUSTE_POSITIVO = "AJUSTE_POSITIVO", "Ajuste positivo"
    AJUSTE_NEGATIVO = "AJUSTE_NEGATIVO", "Ajuste negativo"
    SALIDA_TRANSFERENCIA = "SALIDA_TRANSFERENCIA", "Salida por transferencia"
    ENTRADA_TRANSFERENCIA = "ENTRADA_TRANSFERENCIA", "Entrada por transferencia"


TIPOS_ENTRADA = [TipoMovimiento.ENTRADA_COMPRA, TipoMovimiento.AJUSTE_POSITIVO, TipoMovimiento.ENTRADA_TRANSFERENCIA]
TIPOS_SALIDA = [TipoMovimiento.SALIDA_VENTA, TipoMovimiento.AJUSTE_NEGATIVO, TipoMovimiento.SALIDA_TRANSFERENCIA]
TIPOS_AJUSTE = [TipoMovimiento.AJUSTE_POSITIVO, TipoMovimiento.AJUSTE_NEGATIVO]


class MotivoAjuste(models.TextChoices):
    INVENTARIO_INICIAL = "INVENTARIO_INICIAL", "Inventario inicial"
    MERMA = "MERMA", "Merma"
    PRODUCTO_DANADO = "PRODUCTO_DANADO", "Producto dañado"
    PERDIDA = "PERDIDA", "Pérdida"
    DIFERENCIA_CONTEO = "DIFERENCIA_CONTEO", "Diferencia de conteo"


MENSAJE_RN06 = "Los movimientos de inventario no se modifican ni se eliminan."  # RN06


class MovimientosQuerySet(models.QuerySet):
    """RN06: bloquea también los cambios masivos (update/delete sobre varios registros)."""

    def update(self, **kwargs):
        raise ErrorDeNegocio(MENSAJE_RN06)

    def delete(self):
        raise ErrorDeNegocio(MENSAJE_RN06)


class MovimientoInventario(models.Model):
    fecha_hora = models.DateTimeField("fecha y hora", auto_now_add=True, db_index=True)
    tipo = models.CharField(max_length=25, choices=TipoMovimiento.choices)
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name="movimientos")
    sede = models.ForeignKey(Sede, on_delete=models.PROTECT, related_name="movimientos")
    cantidad = models.IntegerField()
    stock_resultante = models.IntegerField()
    motivo = models.CharField(max_length=20, choices=MotivoAjuste.choices, null=True, blank=True)
    documento_referencia = models.CharField("documento de referencia", max_length=20)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="movimientos")

    objects = MovimientosQuerySet.as_manager()

    class Meta:
        ordering = ["-fecha_hora", "-id"]
        verbose_name = "movimiento de inventario"
        verbose_name_plural = "movimientos de inventario"
        constraints = [
            models.CheckConstraint(condition=Q(cantidad__gt=0), name="movimiento_cantidad_mayor_0"),
            models.CheckConstraint(condition=Q(stock_resultante__gte=0), name="movimiento_stock_resultante_no_negativo"),
            models.CheckConstraint(condition=Q(tipo__in=TipoMovimiento.values), name="movimiento_tipo_valido"),
            # El motivo va solo en los ajustes, y en ellos es obligatorio.
            # (motivo__isnull=False es necesario: en SQL, «NULL IN (...)» no es falso y pasaría el CHECK).
            models.CheckConstraint(
                condition=(Q(tipo__in=TIPOS_AJUSTE) & Q(motivo__isnull=False) & Q(motivo__in=MotivoAjuste.values))
                | (~Q(tipo__in=TIPOS_AJUSTE) & Q(motivo__isnull=True)),
                name="movimiento_motivo_solo_en_ajustes",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:  # RN06
            raise ErrorDeNegocio(MENSAJE_RN06)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):  # RN06
        raise ErrorDeNegocio(MENSAJE_RN06)

    def __str__(self):
        return f"{self.get_tipo_display()} – {self.producto.codigo} x{self.cantidad} ({self.sede})"


class EstadoTransferencia(models.TextChoices):
    ENVIADA = "ENVIADA", "Enviada"
    RECIBIDA = "RECIBIDA", "Recibida"


class Transferencia(DocumentoNumerado):
    PREFIJO = "TR"

    fecha_envio = models.DateTimeField("fecha de envío", auto_now_add=True)
    sede_origen = models.ForeignKey(Sede, on_delete=models.PROTECT, related_name="transferencias_enviadas", verbose_name="sede de origen")
    sede_destino = models.ForeignKey(Sede, on_delete=models.PROTECT, related_name="transferencias_recibidas", verbose_name="sede de destino")
    estado = models.CharField(max_length=10, choices=EstadoTransferencia.choices, default=EstadoTransferencia.ENVIADA)
    fecha_recepcion = models.DateTimeField("fecha de recepción", null=True, blank=True)
    usuario_envio = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="transferencias_enviadas", verbose_name="enviado por")
    usuario_recepcion = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="transferencias_recibidas", verbose_name="recibido por",
    )

    class Meta:
        ordering = ["-fecha_envio", "-id"]
        verbose_name = "transferencia entre sedes"
        verbose_name_plural = "transferencias entre sedes"
        constraints = [
            models.CheckConstraint(condition=~Q(sede_origen=F("sede_destino")), name="transferencia_sedes_distintas"),
            models.CheckConstraint(condition=Q(estado__in=EstadoTransferencia.values), name="transferencia_estado_valido"),
            # Enviada: aún sin datos de recepción. Recibida: con fecha y usuario de recepción.
            models.CheckConstraint(
                condition=Q(estado=EstadoTransferencia.ENVIADA, fecha_recepcion__isnull=True, usuario_recepcion__isnull=True)
                | Q(estado=EstadoTransferencia.RECIBIDA, fecha_recepcion__isnull=False, usuario_recepcion__isnull=False),
                name="transferencia_datos_recepcion_segun_estado",
            ),
        ]


class DetalleTransferencia(models.Model):
    transferencia = models.ForeignKey(Transferencia, on_delete=models.CASCADE, related_name="detalles")
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name="detalles_transferencia")
    cantidad = models.IntegerField()

    class Meta:
        verbose_name = "detalle de transferencia"
        verbose_name_plural = "detalles de transferencia"
        constraints = [
            models.CheckConstraint(condition=Q(cantidad__gt=0), name="detalletransferencia_cantidad_mayor_0"),
            models.UniqueConstraint(fields=["transferencia", "producto"], name="detalletransferencia_unico_producto"),
        ]

    def __str__(self):
        return f"{self.producto.codigo} x{self.cantidad}"
