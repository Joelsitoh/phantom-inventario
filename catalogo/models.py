"""Modelos de la app catálogo: e_Categoria y e_Producto (PLAN_SISTEMA sección 4)."""

from django.db import models
from django.db.models import Q


class Categoria(models.Model):
    nombre = models.CharField(max_length=60, unique=True)
    descripcion = models.TextField("descripción", blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "categoría"
        verbose_name_plural = "categorías"

    def __str__(self):
        return self.nombre


class Plataforma(models.TextChoices):
    PLAYSTATION = "PLAYSTATION", "PlayStation"
    XBOX = "XBOX", "Xbox"
    NINTENDO_SWITCH = "NINTENDO_SWITCH", "Nintendo Switch"
    PC = "PC", "PC"
    OTRA = "OTRA", "Otra"


class Producto(models.Model):
    """Producto de la tienda. Su stock por sede vive en inventario.ProductoSede (README 6.1)."""

    codigo = models.CharField("código", max_length=30, unique=True, help_text="Código de barras.")
    nombre = models.CharField(max_length=150, db_index=True)  # índice: búsquedas rápidas (RNF04)
    descripcion = models.TextField("descripción", blank=True)
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name="productos", verbose_name="categoría")
    plataforma = models.CharField(max_length=20, choices=Plataforma.choices)
    marca = models.CharField(max_length=60)
    precio_venta = models.DecimalField("precio de venta", max_digits=10, decimal_places=2)
    costo = models.DecimalField(max_digits=10, decimal_places=2)
    stock_minimo = models.IntegerField("stock mínimo")
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "producto"
        verbose_name_plural = "productos"
        constraints = [
            models.CheckConstraint(condition=Q(precio_venta__gt=0), name="producto_precio_venta_mayor_0"),
            models.CheckConstraint(condition=Q(costo__gte=0), name="producto_costo_no_negativo"),
            models.CheckConstraint(condition=Q(stock_minimo__gte=0), name="producto_stock_minimo_no_negativo"),
            models.CheckConstraint(condition=Q(plataforma__in=Plataforma.values), name="producto_plataforma_valida"),
        ]

    def __str__(self):
        return f"{self.codigo} - {self.nombre}"
