"""E1 – Restricciones de proveedores, órdenes, solicitudes y ventas."""

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from compras.models import DetalleOrdenCompra, OrdenCompra, Proveedor, SolicitudReposicion
from core.models import Rol
from core.tests.ayudantes import crear_producto, crear_sede, crear_usuario
from ventas.models import Cliente


class RestriccionesComprasTest(TestCase):
    def setUp(self):
        self.sede = crear_sede()
        self.producto = crear_producto()
        self.encargado = crear_usuario(Rol.COMPRAS)
        self.almacenero = crear_usuario(Rol.ALMACENERO, self.sede)
        self.proveedor = Proveedor.objects.create(ruc="20123456789", razon_social="Distribuidora Gamer SAC")

    def crear_orden(self):
        return OrdenCompra.objects.create(proveedor=self.proveedor, sede_destino=self.sede, encargado=self.encargado)

    def test_e1_ruc_duplicado_o_invalido_rechazado(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Proveedor.objects.create(ruc="20123456789", razon_social="Repetido")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Proveedor.objects.create(ruc="123", razon_social="RUC corto")

    def test_e1_recibir_mas_de_lo_pedido_rechazado(self):
        orden = self.crear_orden()
        with self.assertRaises(IntegrityError), transaction.atomic():
            DetalleOrdenCompra.objects.create(
                orden=orden, producto=self.producto, cantidad=5, costo_unitario=Decimal("10"),
                subtotal=Decimal("50"), cantidad_recibida=6,
            )

    def test_e1_solicitud_atendida_sin_orden_rechazada(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            SolicitudReposicion.objects.create(
                sede=self.sede, producto=self.producto, cantidad_solicitada=4,
                solicitante=self.almacenero, estado="ATENDIDA",
            )

    def test_e1_no_se_borra_un_proveedor_con_ordenes(self):
        # PROTECT: lo que tiene historia no se puede borrar.
        self.crear_orden()
        with self.assertRaises(ProtectedError):
            self.proveedor.delete()

    def test_e1_cliente_con_documento_duplicado_rechazado(self):
        Cliente.objects.create(tipo_documento="DNI", numero_documento="44556677", nombre="Ana Torres")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Cliente.objects.create(tipo_documento="DNI", numero_documento="44556677", nombre="Otra persona")
