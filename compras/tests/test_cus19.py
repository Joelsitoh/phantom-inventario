"""E8 - CUS19 Registrar recepción de mercadería (básico, 2.1, 6.1, 7.1)."""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from compras import services
from compras.models import EstadoOrden, NotaRecepcion, Proveedor
from core.models import Rol
from core.tests.ayudantes import crear_categoria, crear_producto, crear_sede, crear_usuario
from inventario import services as inventario
from inventario.models import MovimientoInventario, TipoMovimiento as T

URL = reverse("compras:recepcion")


class Cus19RecepcionTest(TestCase):
    def setUp(self):
        self.trujillo = crear_sede("TRU", "Trujillo")
        self.chiclayo = crear_sede("CIX", "Chiclayo")
        categoria = crear_categoria()
        self.halo = crear_producto("7750000000031", categoria, nombre="Halo Infinite", costo=Decimal("100"))
        self.forza = crear_producto("7750000000048", categoria, nombre="Forza Horizon 5", costo=Decimal("120"))
        self.almacenero = crear_usuario(Rol.ALMACENERO, self.trujillo)
        self.compras = crear_usuario(Rol.COMPRAS)
        proveedor = Proveedor.objects.create(ruc="20601111111", razon_social="Distribuidora Andina S.A.C.")
        self.orden = services.generar_orden(self.compras, proveedor, self.trujillo, [
            {"producto_id": self.halo.pk, "cantidad": 10, "costo": "100.00", "solicitudes": []},
            {"producto_id": self.forza.pk, "cantidad": 4, "costo": "120.00", "solicitudes": []}])
        self.d_halo = self.orden.detalles.get(producto=self.halo)
        self.d_forza = self.orden.detalles.get(producto=self.forza)
        self.client.force_login(self.almacenero)

    def recibir(self, halo, forza, guia="T001-000123", observaciones=""):
        return self.client.post(URL, {"orden": self.orden.pk, f"cantidad_{self.d_halo.pk}": halo,
                                      f"cantidad_{self.d_forza.pk}": forza, "guia_remision": guia,
                                      "observaciones": observaciones}, follow=True)

    def stock(self, producto):
        return inventario.stock_en_sede(producto, self.trujillo)

    def test_cus19_basico_todo_llega_orden_recibida_y_sube_el_stock(self):
        pantalla = self.client.get(URL)
        self.assertEqual(list(pantalla.context["ordenes"]), [self.orden])
        elegida = self.client.get(URL, {"orden": self.orden.pk})
        self.assertEqual([f["valor"] for f in elegida.context["filas"]], [4, 10])   # propone lo pendiente
        respuesta = self.recibir(10, 4, observaciones="Todo conforme")
        nota = NotaRecepcion.objects.get()
        self.assertContains(respuesta, f"Recepción {nota.numero} registrada")
        self.assertEqual(nota.numero, f"NR-{nota.pk:06d}")
        self.assertEqual((nota.guia_remision, nota.almacenero, nota.observaciones), ("T001-000123", self.almacenero, "Todo conforme"))
        self.assertEqual(nota.detalles.count(), 2)
        self.orden.refresh_from_db()
        self.assertEqual(self.orden.estado, EstadoOrden.RECIBIDA)
        self.assertEqual((self.stock(self.halo), self.stock(self.forza)), (10, 4))
        entradas = MovimientoInventario.objects.filter(tipo=T.ENTRADA_COMPRA)
        self.assertEqual(entradas.count(), 2)
        self.assertTrue(all(m.documento_referencia == nota.numero for m in entradas))
        self.assertNotIn(self.orden, self.client.get(URL).context["ordenes"])        # ya no está pendiente

    def test_cus19_fa21_sin_ordenes_pendientes(self):
        self.client.force_login(crear_usuario(Rol.ALMACENERO, self.chiclayo, username="alm.cix"))
        self.assertContains(self.client.get(URL), "No hay órdenes pendientes de recepción")
        services.anular_orden(self.compras, self.orden)
        self.client.force_login(self.almacenero)
        self.assertContains(self.client.get(URL), "No hay órdenes pendientes de recepción")   # anulada: no aparece

    def test_cus19_fa61_cantidades_no_validas(self):
        casos = [
            ((11, 0, "T001-1"), "solo faltan 10"),
            ((0, 0, "T001-1"), "al menos un producto"),
            ((5, 0, ""), "guía de remisión"),
            ((-1, 0, "T001-1"), "no puede ser negativa"),
            (("dos", 0, "T001-1"), "número entero"),
        ]
        for (halo, forza, guia), mensaje in casos:
            with self.subTest(mensaje=mensaje):
                self.assertContains(self.recibir(halo, forza, guia), mensaje)
        self.assertFalse(NotaRecepcion.objects.exists())
        self.assertEqual(self.stock(self.halo), 0)
        self.orden.refresh_from_db()
        self.assertEqual(self.orden.estado, EstadoOrden.EMITIDA)

    def test_cus19_fa71_recepcion_parcial_y_luego_completa(self):
        self.recibir(6, 0)
        self.orden.refresh_from_db()
        self.d_halo.refresh_from_db()
        self.assertEqual(self.orden.estado, EstadoOrden.RECIBIDA_PARCIALMENTE)
        self.assertEqual((self.d_halo.cantidad_recibida, self.d_halo.pendiente), (6, 4))
        self.assertEqual(NotaRecepcion.objects.get().detalles.count(), 1)       # solo lo que llegó
        self.assertIn(self.orden, self.client.get(URL).context["ordenes"])     # sigue pendiente
        self.assertContains(self.recibir(5, 0, "T001-2"), "solo faltan 4")
        self.recibir(4, 4, "T001-2")
        self.orden.refresh_from_db()
        self.assertEqual(self.orden.estado, EstadoOrden.RECIBIDA)
        self.assertEqual((self.stock(self.halo), self.stock(self.forza)), (10, 4))
        self.assertFalse(services.se_puede_anular(self.orden))

    def test_cus19_solo_ordenes_de_su_sede(self):
        otro = crear_usuario(Rol.ALMACENERO, self.chiclayo, username="alm.cix")
        self.client.force_login(otro)
        self.assertIsNone(self.client.get(URL, {"orden": self.orden.pk}).context["orden"])
        respuesta = self.client.post(URL, {"orden": self.orden.pk, f"cantidad_{self.d_halo.pk}": 1,
                                           "guia_remision": "X"}, follow=True)
        self.assertContains(respuesta, "ya no está pendiente de recepción en su sede")
        self.assertFalse(NotaRecepcion.objects.exists())
