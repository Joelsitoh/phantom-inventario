"""E1 - Restricciones de Categoría y Producto."""

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase

from core.tests.ayudantes import crear_categoria, crear_producto


class RestriccionesProductoTest(TestCase):
    def setUp(self):
        self.categoria = crear_categoria()

    def test_e1_codigo_de_producto_duplicado_rechazado(self):
        # CUS05 4.2: el código es único también en la base.
        crear_producto("7501", self.categoria)
        with self.assertRaises(IntegrityError), transaction.atomic():
            crear_producto("7501", self.categoria, nombre="Otro")

    def test_e1_precio_venta_cero_rechazado(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            crear_producto("7502", self.categoria, precio_venta=Decimal("0"))

    def test_e1_costo_negativo_rechazado(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            crear_producto("7503", self.categoria, costo=Decimal("-1"))

    def test_e1_stock_minimo_negativo_rechazado(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            crear_producto("7504", self.categoria, stock_minimo=-1)

    def test_e1_plataforma_inexistente_rechazada(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            crear_producto("7505", self.categoria, plataforma="SEGA")

    def test_e1_nombre_de_categoria_duplicado_rechazado(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            crear_categoria("Videojuegos")
