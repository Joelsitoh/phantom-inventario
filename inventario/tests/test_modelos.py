"""E1 – Restricciones de stock, movimientos y transferencias."""

from django.db import IntegrityError, transaction
from django.test import TestCase

from core.errores import ErrorDeNegocio
from core.models import Rol
from core.tests.ayudantes import crear_producto, crear_sede, crear_usuario
from inventario.models import (
    DetalleTransferencia, MotivoAjuste, MovimientoInventario, ProductoSede, TipoMovimiento, Transferencia,
)


class RestriccionesStockTest(TestCase):
    def setUp(self):
        self.sede = crear_sede()
        self.producto = crear_producto()

    def test_e1_stock_negativo_rechazado(self):
        # RN03: la base de datos nunca acepta stock negativo.
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductoSede.objects.create(producto=self.producto, sede=self.sede, stock=-1)

    def test_e1_stock_negativo_rechazado_al_modificar(self):
        fila = ProductoSede.objects.create(producto=self.producto, sede=self.sede, stock=2)
        fila.stock = -3
        with self.assertRaises(IntegrityError), transaction.atomic():
            fila.save()

    def test_e1_producto_repetido_en_la_misma_sede_rechazado(self):
        ProductoSede.objects.create(producto=self.producto, sede=self.sede)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductoSede.objects.create(producto=self.producto, sede=self.sede)


class RestriccionesMovimientoTest(TestCase):
    def setUp(self):
        self.sede = crear_sede()
        self.producto = crear_producto()
        self.usuario = crear_usuario(Rol.ALMACENERO, self.sede)

    def crear_movimiento(self, **campos):
        datos = {
            "tipo": TipoMovimiento.AJUSTE_POSITIVO, "producto": self.producto, "sede": self.sede,
            "cantidad": 5, "stock_resultante": 5, "motivo": MotivoAjuste.INVENTARIO_INICIAL,
            "documento_referencia": "AJUSTE", "usuario": self.usuario,
        }
        datos.update(campos)
        return MovimientoInventario.objects.create(**datos)

    def test_e1_movimiento_no_se_modifica_ni_se_elimina(self):
        # RN06
        movimiento = self.crear_movimiento()
        movimiento.cantidad = 99
        with self.assertRaises(ErrorDeNegocio):
            movimiento.save()
        with self.assertRaises(ErrorDeNegocio):
            movimiento.delete()
        with self.assertRaises(ErrorDeNegocio):
            MovimientoInventario.objects.filter(pk=movimiento.pk).update(cantidad=1)
        with self.assertRaises(ErrorDeNegocio):
            MovimientoInventario.objects.all().delete()
        movimiento.refresh_from_db()
        self.assertEqual(movimiento.cantidad, 5)

    def test_e1_cantidad_cero_rechazada(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.crear_movimiento(cantidad=0)

    def test_e1_ajuste_sin_motivo_rechazado(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.crear_movimiento(motivo=None)

    def test_e1_venta_con_motivo_rechazada(self):
        # El motivo solo va en los ajustes.
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.crear_movimiento(tipo=TipoMovimiento.SALIDA_VENTA, documento_referencia="CV-000001")


class RestriccionesTransferenciaTest(TestCase):
    def setUp(self):
        self.origen = crear_sede("TRU", "Trujillo")
        self.destino = crear_sede("CIX", "Chiclayo")
        self.usuario = crear_usuario(Rol.ALMACENERO, self.origen)

    def test_e1_transferencia_a_la_misma_sede_rechazada(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Transferencia.objects.create(sede_origen=self.origen, sede_destino=self.origen, usuario_envio=self.usuario)

    def test_e1_numeracion_correlativa(self):
        transferencia = Transferencia.objects.create(
            sede_origen=self.origen, sede_destino=self.destino, usuario_envio=self.usuario,
        )
        self.assertIsNone(transferencia.numero)
        transferencia.asignar_numero()
        transferencia.refresh_from_db()
        self.assertEqual(transferencia.numero, f"TR-{transferencia.pk:06d}")

    def test_e1_recibida_sin_datos_de_recepcion_rechazada(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Transferencia.objects.create(
                sede_origen=self.origen, sede_destino=self.destino, usuario_envio=self.usuario, estado="RECIBIDA",
            )

    def test_e1_detalle_se_borra_con_su_documento_y_cantidad_mayor_0(self):
        transferencia = Transferencia.objects.create(
            sede_origen=self.origen, sede_destino=self.destino, usuario_envio=self.usuario,
        )
        producto = crear_producto()
        with self.assertRaises(IntegrityError), transaction.atomic():
            DetalleTransferencia.objects.create(transferencia=transferencia, producto=producto, cantidad=0)
        DetalleTransferencia.objects.create(transferencia=transferencia, producto=producto, cantidad=2)
        transferencia.delete()  # composición: CASCADE solo en los detalles
        self.assertFalse(DetalleTransferencia.objects.exists())
