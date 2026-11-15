"""Pruebas de VALORES LÍMITE (Boundary Value Analysis).

En cada límite se prueba el valor justo en el borde (debe aceptarse) y el que lo pasa por uno
(debe rechazarse con un mensaje claro, nunca con un error del servidor).
"""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from catalogo.models import Producto
from core.errores import DatosNoValidos, StockInsuficiente
from core.models import Rol
from core.tests.ayudantes import crear_categoria, crear_producto, crear_sede, crear_usuario
from core.validaciones import CANTIDAD_MAXIMA
from inventario import services as inventario
from inventario.models import MotivoAjuste, TipoMovimiento as T
from ventas import services as ventas


class LimitesDeCantidadYStockTest(TestCase):
    def setUp(self):
        self.sede = crear_sede()
        self.almacenero = crear_usuario(Rol.ALMACENERO, self.sede)
        self.producto = crear_producto("7750000000062", crear_categoria(), stock_minimo=3)
        inventario.registrar_ajuste(self.almacenero, self.producto, T.AJUSTE_POSITIVO, 5, MotivoAjuste.INVENTARIO_INICIAL)

    def test_limite_cantidad_0_1_maxima_y_maxima_mas_1(self):
        for cantidad, valida in ((0, False), (1, True), (CANTIDAD_MAXIMA, True), (CANTIDAD_MAXIMA + 1, False), (-1, False)):
            with self.subTest(cantidad=cantidad):
                borrador = ventas.borrador_vacio()
                if valida and cantidad > 5:
                    with self.assertRaises(StockInsuficiente):        # la cantidad es válida, pero no hay stock
                        ventas.agregar_al_borrador(borrador, self.producto, cantidad, self.sede)
                elif valida:
                    ventas.agregar_al_borrador(borrador, self.producto, cantidad, self.sede)
                else:
                    with self.assertRaises(DatosNoValidos):
                        ventas.agregar_al_borrador(borrador, self.producto, cantidad, self.sede)

    def test_limite_vender_justo_todo_el_stock_y_uno_mas(self):
        borrador = ventas.borrador_vacio()
        with self.assertRaises(StockInsuficiente):                     # 6 cuando hay 5
            ventas.agregar_al_borrador(borrador, self.producto, 6, self.sede)
        ventas.agregar_al_borrador(borrador, self.producto, 5, self.sede)   # justo lo que hay
        vendedor = crear_usuario(Rol.VENDEDOR, self.sede)
        ventas.registrar_venta(vendedor, {"tipo": "DNI", "numero": "72345678", "nombre": "Ana Torres"}, borrador["items"])
        self.assertEqual(inventario.stock_en_sede(self.producto, self.sede), 0)   # queda en 0, nunca negativo

    def test_limite_ajuste_negativo_igual_al_stock_y_uno_mas(self):
        with self.assertRaises(StockInsuficiente):
            inventario.registrar_ajuste(self.almacenero, self.producto, T.AJUSTE_NEGATIVO, 6, MotivoAjuste.MERMA)
        inventario.registrar_ajuste(self.almacenero, self.producto, T.AJUSTE_NEGATIVO, 5, MotivoAjuste.MERMA)
        self.assertEqual(inventario.stock_en_sede(self.producto, self.sede), 0)

    def test_limite_alerta_stock_igual_al_minimo_y_uno_mas(self):
        # RN07: «igual o menor» al mínimo = en reposición; uno más ya no.
        self.assertTrue(inventario.esta_en_stock_minimo(3, 3))
        self.assertTrue(inventario.esta_en_stock_minimo(0, 3))
        self.assertFalse(inventario.esta_en_stock_minimo(4, 3))
        self.assertTrue(inventario.esta_en_stock_minimo(0, 0))    # mínimo 0: solo alerta cuando se agota

    def test_limite_numero_enorme_en_pantalla_no_rompe_nada(self):
        self.client.force_login(self.almacenero)
        url = reverse("inventario:ajuste")
        for cantidad in ("10000", "3000000000", "99999999999999999999"):
            with self.subTest(cantidad=cantidad):
                respuesta = self.client.post(url, {"producto": self.producto.pk, "tipo": T.AJUSTE_POSITIVO,
                                                   "cantidad": cantidad, "motivo": MotivoAjuste.DIFERENCIA_CONTEO})
                self.assertEqual(respuesta.status_code, 200)
                self.assertContains(respuesta, f"no puede ser mayor que {CANTIDAD_MAXIMA}")
        self.assertEqual(inventario.stock_en_sede(self.producto, self.sede), 5)


class LimitesDeDocumentosYTextosTest(TestCase):
    def test_limite_dni_7_8_9_digitos(self):
        for numero, valido in (("1234567", False), ("12345678", True), ("123456789", False)):
            with self.subTest(numero=numero):
                if valido:
                    self.assertEqual(ventas.validar_documento("DNI", numero), numero)
                else:
                    with self.assertRaises(DatosNoValidos):
                        ventas.validar_documento("DNI", numero)

    def test_limite_ruc_10_11_12_digitos(self):
        for numero, valido in (("2060111111", False), ("20601111111", True), ("206011111111", False)):
            with self.subTest(numero=numero):
                if valido:
                    ventas.validar_documento("RUC", numero)
                else:
                    with self.assertRaises(DatosNoValidos):
                        ventas.validar_documento("RUC", numero)

    def test_limite_carne_de_extranjeria_8_9_12_13(self):
        for numero, valido in (("A1234567", False), ("001234567", True), ("A12345678901", True), ("A123456789012", False)):
            with self.subTest(numero=numero):
                if valido:
                    ventas.validar_documento("CE", numero)
                else:
                    with self.assertRaises(DatosNoValidos):
                        ventas.validar_documento("CE", numero)


class LimitesDePreciosTest(TestCase):
    def setUp(self):
        self.categoria = crear_categoria()
        self.client.force_login(crear_usuario(Rol.ADMINISTRADOR))
        self.url = reverse("catalogo:producto_nuevo")

    def datos(self, **cambios):
        datos = {"codigo": "7751234567890", "nombre": "Hollow Knight", "descripcion": "", "categoria": self.categoria.pk,
                 "plataforma": "NINTENDO_SWITCH", "marca": "Team Cherry", "precio_venta": "89.90", "costo": "55.00",
                 "stock_minimo": "3"}
        datos.update(cambios)
        return datos

    def assertRechaza(self, campo, **cambios):
        respuesta = self.client.post(self.url, self.datos(**cambios))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context["formulario"].errors.get(campo), cambios)

    def test_limite_precio_0_00_y_0_01(self):
        self.assertRechaza("precio_venta", precio_venta="0.00", costo="0.00")
        self.assertRedirects(self.client.post(self.url, self.datos(precio_venta="0.01", costo="0.00")),
                             reverse("catalogo:productos"))

    def test_limite_precio_igual_al_costo_y_un_centimo_menos(self):
        self.assertRechaza("precio_venta", precio_venta="54.99", costo="55.00")
        self.client.post(self.url, self.datos(precio_venta="55.00", costo="55.00"))   # vender al costo se permite
        self.assertTrue(Producto.objects.filter(codigo="7751234567890").exists())

    def test_limite_monto_maximo(self):
        self.assertRechaza("precio_venta", precio_venta="100000.00", costo="55.00")
        self.assertRechaza("costo", precio_venta="99999.99", costo="100000.00")
        self.client.post(self.url, self.datos(precio_venta="99999.99", costo="99999.99"))
        self.assertEqual(Producto.objects.get(codigo="7751234567890").precio_venta, Decimal("99999.99"))

    def test_limite_stock_minimo_menos_1_0_maximo_y_maximo_mas_1(self):
        self.assertRechaza("stock_minimo", stock_minimo="-1")
        self.assertRechaza("stock_minimo", stock_minimo=str(CANTIDAD_MAXIMA + 1))
        self.client.post(self.url, self.datos(stock_minimo="0"))
        self.client.post(self.url, self.datos(codigo="7751234567891", stock_minimo=str(CANTIDAD_MAXIMA)))
        self.assertEqual(Producto.objects.count(), 2)

    def test_limite_mas_de_dos_decimales(self):
        self.assertRechaza("precio_venta", precio_venta="89.999")


class LimitesDeFechasTest(TestCase):
    def setUp(self):
        self.client.force_login(crear_usuario(Rol.ADMINISTRADOR))

    def test_limite_desde_igual_a_hasta_y_desde_posterior(self):
        url = reverse("inventario:movimientos")
        respuesta = self.client.get(url, {"desde": "2026-11-13", "hasta": "2026-11-13"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(respuesta.context["formulario"].errors)
        respuesta = self.client.get(url, {"desde": "2026-11-14", "hasta": "2026-11-13"})
        self.assertIn("hasta", respuesta.context["formulario"].errors)

    def test_fecha_inexistente(self):
        respuesta = self.client.get(reverse("inventario:movimientos"), {"desde": "2026-02-30"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("desde", respuesta.context["formulario"].errors)
