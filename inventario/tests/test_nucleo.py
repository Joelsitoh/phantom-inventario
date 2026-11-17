"""E3 - Núcleo de inventario (PLAN_SISTEMA secciones 6 y 10)."""

import threading
import time
import unittest

from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase

from core.errores import DatosNoValidos, StockInsuficiente
from core.models import Rol
from core.tests.ayudantes import crear_producto, crear_sede, crear_usuario
from inventario import services
from inventario.models import MotivoAjuste, MovimientoInventario, ProductoSede, TipoMovimiento as T

INICIAL = MotivoAjuste.INVENTARIO_INICIAL


class ActualizarStockTest(TestCase):
    def setUp(self):
        self.sede = crear_sede()
        self.producto = crear_producto()
        self.usuario = crear_usuario(Rol.ALMACENERO, self.sede)

    def actualizar(self, cantidad, tipo, motivo=None, referencia="DOC-1"):
        return services.actualizar_stock(self.producto, self.sede, cantidad, tipo, self.usuario, referencia, motivo)

    def stock(self):
        return services.stock_en_sede(self.producto, self.sede)

    def test_nucleo_entrada_suma_y_crea_movimiento(self):
        movimiento = self.actualizar(10, T.AJUSTE_POSITIVO, INICIAL, "AJUSTE")
        self.assertEqual(self.stock(), 10)
        self.assertEqual(movimiento.stock_resultante, 10)
        self.assertEqual(movimiento.cantidad, 10)
        self.assertEqual(movimiento.usuario, self.usuario)
        self.assertEqual(movimiento.documento_referencia, "AJUSTE")

    def test_nucleo_salida_resta(self):
        self.actualizar(10, T.ENTRADA_COMPRA, referencia="NR-000001")
        self.actualizar(4, T.SALIDA_VENTA, referencia="CV-000001")
        self.assertEqual(self.stock(), 6)

    def test_nucleo_cada_cambio_crea_un_movimiento_con_el_stock_resultante(self):
        pasos = [(10, T.ENTRADA_COMPRA, None, 10), (3, T.SALIDA_VENTA, None, 7),
                 (2, T.SALIDA_TRANSFERENCIA, None, 5), (4, T.ENTRADA_TRANSFERENCIA, None, 9),
                 (1, T.AJUSTE_NEGATIVO, MotivoAjuste.MERMA, 8)]
        for cantidad, tipo, motivo, esperado in pasos:
            self.actualizar(cantidad, tipo, motivo)
        movimientos = list(MovimientoInventario.objects.order_by("id"))
        self.assertEqual(len(movimientos), len(pasos))
        self.assertEqual([m.stock_resultante for m in movimientos], [p[3] for p in pasos])
        self.assertEqual(self.stock(), 8)

    def test_nucleo_stock_nunca_negativo(self):
        # RN03: se rechaza y no cambia nada (ni stock ni movimientos).
        self.actualizar(2, T.ENTRADA_COMPRA)
        with self.assertRaises(StockInsuficiente) as error:
            self.actualizar(3, T.SALIDA_VENTA)
        self.assertIn("hay 2", error.exception.mensaje)
        self.assertEqual(self.stock(), 2)
        self.assertEqual(MovimientoInventario.objects.count(), 1)

    def test_nucleo_crea_la_fila_de_stock_si_no_existe(self):
        self.assertFalse(ProductoSede.objects.exists())
        self.actualizar(5, T.ENTRADA_COMPRA)
        self.assertEqual(ProductoSede.objects.get().stock, 5)

    def test_nucleo_datos_no_validos(self):
        casos = [(0, T.ENTRADA_COMPRA, None), (-2, T.ENTRADA_COMPRA, None), (1.5, T.ENTRADA_COMPRA, None),
                 (1, "REGALO", None), (1, T.AJUSTE_POSITIVO, None), (1, T.SALIDA_VENTA, MotivoAjuste.MERMA)]
        for cantidad, tipo, motivo in casos:
            with self.subTest(cantidad=cantidad, tipo=tipo, motivo=motivo), self.assertRaises(DatosNoValidos):
                self.actualizar(cantidad, tipo, motivo)
        with self.assertRaises(DatosNoValidos):
            self.actualizar(1, T.ENTRADA_COMPRA, referencia="")
        self.assertFalse(MovimientoInventario.objects.exists())

    def test_nucleo_un_error_posterior_deshace_todo(self):
        # RNF08: si la operación que llama (ej. una venta) falla después, el stock vuelve atrás.
        self.actualizar(5, T.ENTRADA_COMPRA)
        with self.assertRaises(RuntimeError), transaction.atomic():
            self.actualizar(2, T.SALIDA_VENTA)
            raise RuntimeError("falla en otro paso de la venta")
        self.assertEqual(self.stock(), 5)
        self.assertEqual(MovimientoInventario.objects.count(), 1)

    def test_nucleo_verificar_stock_no_modifica(self):
        self.actualizar(3, T.ENTRADA_COMPRA)
        self.assertEqual(services.verificar_stock(self.producto, self.sede, 3), (3, True))
        self.assertEqual(services.verificar_stock(self.producto, self.sede, 4), (3, False))
        self.assertEqual(self.stock(), 3)
        self.assertEqual(MovimientoInventario.objects.count(), 1)

    def test_nucleo_existencias_de_producto_y_sede_nuevos(self):
        otra = crear_sede("CIX", "Chiclayo")
        services.asegurar_existencias_de_producto(self.producto)
        self.assertEqual(ProductoSede.objects.filter(producto=self.producto, stock=0).count(), 2)
        nuevo = crear_producto("9999", self.producto.categoria)
        services.asegurar_existencias_de_sede(otra)
        self.assertTrue(ProductoSede.objects.filter(producto=nuevo, sede=otra, stock=0).exists())


class BuscarProductoTest(TestCase):
    def setUp(self):
        self.p1 = crear_producto("7750001", nombre="Mario Kart 8 Deluxe")
        self.p2 = crear_producto("7750002", self.p1.categoria, nombre="Super Mario Odyssey")
        self.inactivo = crear_producto("7750003", self.p1.categoria, nombre="Mario Party", activo=False)

    def test_busca_por_codigo_exacto_y_por_nombre(self):
        self.assertEqual(list(services.buscar_producto("7750002")), [self.p2])
        self.assertEqual(set(services.buscar_producto("mario")), {self.p1, self.p2})

    def test_no_devuelve_inactivos_ni_busca_vacio(self):
        self.assertNotIn(self.inactivo, services.buscar_producto("Mario"))
        self.assertFalse(services.buscar_producto("   ").exists())


@unittest.skipUnless(connection.vendor == "postgresql", "La prueba de concurrencia necesita PostgreSQL")
class ConcurrenciaTest(TransactionTestCase):
    """RNF08: dos ventas simultáneas de la última unidad → solo una se registra."""

    def test_rnf08_dos_ventas_simultaneas_del_ultimo_producto(self):
        sede = crear_sede()
        producto = crear_producto()
        usuario = crear_usuario(Rol.VENDEDOR, sede)
        services.actualizar_stock(producto, sede, 1, T.ENTRADA_COMPRA, usuario, "NR-000001")

        primera_bloqueo = threading.Event()
        resultados = {}

        def vendedor_a():
            try:
                with transaction.atomic():
                    services.actualizar_stock(producto, sede, 1, T.SALIDA_VENTA, usuario, "CV-A")
                    primera_bloqueo.set()   # ya tiene la fila bloqueada
                    time.sleep(0.6)         # tarda en terminar su venta
                resultados["A"] = "registrada"
            except StockInsuficiente:
                resultados["A"] = "rechazada"
            finally:
                connection.close()

        def vendedor_b():
            primera_bloqueo.wait(5)
            try:
                services.actualizar_stock(producto, sede, 1, T.SALIDA_VENTA, usuario, "CV-B")
                resultados["B"] = "registrada"
            except StockInsuficiente:
                resultados["B"] = "rechazada"
            finally:
                connection.close()

        hilos = [threading.Thread(target=vendedor_a), threading.Thread(target=vendedor_b)]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join(15)

        self.assertEqual(resultados, {"A": "registrada", "B": "rechazada"})
        self.assertEqual(services.stock_en_sede(producto, sede), 0)
        self.assertEqual(MovimientoInventario.objects.filter(tipo=T.SALIDA_VENTA).count(), 1)
