"""E6 - CUS12 Registrar venta (básico y alternos 4.1, 4.2, 5.1, 5.2, 6.1), CUS11 y CUS13."""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from core.errores import StockInsuficiente
from core.models import Rol
from core.tests.ayudantes import crear_categoria, crear_producto, crear_sede, crear_usuario
from inventario import services as inventario
from inventario.models import MotivoAjuste, MovimientoInventario, TipoMovimiento as T
from ventas import services
from ventas.models import Cliente, ComprobanteVenta

U = {n: reverse(f"ventas:{n}") for n in ("registrar_venta", "venta_agregar", "venta_cliente",
                                          "venta_confirmar", "venta_cancelar")}


class BaseVenta(TestCase):
    def setUp(self):
        self.trujillo = crear_sede("TRU", "Trujillo")
        self.chiclayo = crear_sede("CIX", "Chiclayo")
        categoria = crear_categoria()
        self.kart = crear_producto("7750000000062", categoria, nombre="Mario Kart 8 Deluxe", precio_venta=Decimal("249.90"))
        self.mochila = crear_producto("7750000000208", categoria, nombre="Mochila Super Mario", precio_venta=Decimal("129.90"))
        self.dualsense = crear_producto("7750000000116", categoria, nombre="Control DualSense", precio_venta=Decimal("329.90"))
        self.vendedor = crear_usuario(Rol.VENDEDOR, self.trujillo)
        almacenero = crear_usuario(Rol.ALMACENERO, self.trujillo)
        for producto, cantidad in ((self.kart, 5), (self.mochila, 3), (self.dualsense, 1)):
            inventario.registrar_ajuste(almacenero, producto, T.AJUSTE_POSITIVO, cantidad, MotivoAjuste.INVENTARIO_INICIAL)
        self.cliente = Cliente.objects.create(tipo_documento="DNI", numero_documento="72345678", nombre="Ana Torres")
        self.client.force_login(self.vendedor)

    def agregar(self, texto, cantidad=1, **extra):
        return self.client.post(U["venta_agregar"], {"texto": texto, "cantidad": cantidad, **extra}, follow=True)

    def confirmar(self, tipo="DNI", numero="72345678", nombre=""):
        return self.client.post(U["venta_confirmar"], {"tipo_documento": tipo, "numero_documento": numero,
                                                       "nombre": nombre}, follow=True)

    def stock(self, producto):
        return inventario.stock_en_sede(producto, self.trujillo)


class Cus12RegistrarVentaTest(BaseVenta):
    def test_cus12_basico_registra_descuenta_stock_y_genera_comprobante(self):
        self.agregar("7750000000062", 2)
        self.agregar("7750000000208", 1)
        self.client.post(U["venta_cliente"], {"tipo_documento": "DNI", "numero_documento": "72345678", "nombre": ""})
        respuesta = self.confirmar()
        comprobante = ComprobanteVenta.objects.get()
        self.assertRedirects(respuesta, reverse("ventas:comprobante", args=[comprobante.pk]))
        self.assertContains(respuesta, f"Venta registrada. Comprobante {comprobante.numero}.")
        self.assertEqual(comprobante.numero, f"CV-{comprobante.pk:06d}")                       # CUS13
        self.assertEqual(comprobante.total, Decimal("629.70"))                                  # 2×249.90 + 129.90
        self.assertEqual((comprobante.cliente, comprobante.vendedor, comprobante.sede),
                         (self.cliente, self.vendedor, self.trujillo))
        self.assertEqual(comprobante.detalles.count(), 2)
        self.assertEqual((self.stock(self.kart), self.stock(self.mochila)), (3, 2))
        salidas = MovimientoInventario.objects.filter(tipo=T.SALIDA_VENTA)
        self.assertEqual(salidas.count(), 2)
        self.assertTrue(all(m.documento_referencia == comprobante.numero for m in salidas))
        self.assertNotIn("venta_borrador", self.client.session)                                 # borrador limpio

    def test_cus12_cliente_nuevo_se_registra(self):
        self.agregar("7750000000062")
        self.confirmar(tipo="RUC", numero="20604444444", nombre="Inversiones Gamer Norte S.A.C.")
        self.assertTrue(Cliente.objects.filter(numero_documento="20604444444").exists())
        self.assertEqual(ComprobanteVenta.objects.get().cliente.nombre, "Inversiones Gamer Norte S.A.C.")

    def test_cus12_buscar_cliente_existente_y_nuevo(self):
        self.client.post(U["venta_cliente"], {"tipo_documento": "DNI", "numero_documento": "72345678"})
        self.assertTrue(self.client.session["venta_borrador"]["cliente"]["existe"])
        self.assertEqual(self.client.session["venta_borrador"]["cliente"]["nombre"], "Ana Torres")
        respuesta = self.client.post(U["venta_cliente"], {"tipo_documento": "DNI", "numero_documento": "70000099"}, follow=True)
        self.assertContains(respuesta, "Cliente nuevo")

    def test_cus12_varias_coincidencias_muestra_lista_y_agrega_la_elegida(self):
        respuesta = self.agregar("mario")
        self.assertEqual(len(respuesta.context["coincidencias"]), 2)
        self.assertEqual(respuesta.context["detalle"], [])
        self.agregar("mario", 1, producto_id=self.mochila.pk)
        self.assertEqual(self.client.session["venta_borrador"]["items"], [{"producto_id": self.mochila.pk, "cantidad": 1}])

    def test_cus12_fa41_producto_no_encontrado(self):
        respuesta = self.agregar("zelda")
        self.assertContains(respuesta, "Producto no encontrado.")
        inactivo = crear_producto("7759999999999", self.kart.categoria, nombre="Juego retirado", activo=False)
        self.assertContains(self.agregar(inactivo.codigo), "Producto no encontrado.")
        self.assertEqual(respuesta.context["detalle"], [])

    def test_cus12_fa42_stock_insuficiente_muestra_disponible_y_no_agrega(self):
        respuesta = self.agregar("7750000000116", 2)
        self.assertContains(respuesta, "Stock insuficiente de «Control DualSense»: hay 1 en Trujillo.")
        self.assertEqual(respuesta.context["detalle"], [])

    def test_cus12_fa42_verifica_la_suma_si_ya_esta_en_el_detalle(self):
        self.agregar("7750000000062", 4)
        respuesta = self.agregar("7750000000062", 2)
        self.assertContains(respuesta, "hay 5 en Trujillo y ya hay 4 en esta venta")
        self.assertEqual(respuesta.context["detalle"][0]["cantidad"], 4)

    def test_cus12_fa51_quitar_producto_recalcula_total(self):
        self.agregar("7750000000062", 1)
        self.agregar("7750000000208", 1)
        respuesta = self.client.post(reverse("ventas:venta_quitar", args=[self.kart.pk]), follow=True)
        self.assertEqual([l["producto"] for l in respuesta.context["detalle"]], [self.mochila])
        self.assertEqual(respuesta.context["total"], Decimal("129.90"))

    def test_cus12_lo_escrito_del_cliente_no_se_pierde_al_agregar_o_quitar(self):
        cliente = {"tipo_documento": "DNI", "numero_documento": "45678912", "nombre": "Rosa Medina"}
        self.agregar("7750000000062", 1, **cliente)
        respuesta = self.client.post(reverse("ventas:venta_quitar", args=[self.kart.pk]), cliente, follow=True)
        inicial = respuesta.context["form_cliente"].initial
        self.assertEqual((inicial["numero_documento"], inicial["nombre"]), ("45678912", "Rosa Medina"))
        # si cambia el documento de un cliente ya encontrado, deja de ser «registrado»
        self.client.post(U["venta_cliente"], {"tipo_documento": "DNI", "numero_documento": "72345678"})
        respuesta = self.agregar("7750000000208", 1, tipo_documento="DNI", numero_documento="11111111", nombre="")
        self.assertFalse(respuesta.context["cliente"]["existe"])
        self.assertEqual(respuesta.context["form_cliente"].initial["nombre"], "")

    def test_cus12_fa52_cancelar_venta_no_registra_nada(self):
        self.agregar("7750000000062", 2)
        respuesta = self.client.post(U["venta_cancelar"], follow=True)
        self.assertContains(respuesta, "Venta cancelada. No se registró nada.")
        self.assertEqual(respuesta.context["detalle"], [])
        self.assertFalse(ComprobanteVenta.objects.exists())
        self.assertEqual(self.stock(self.kart), 5)

    def test_cus12_fa61_venta_no_valida(self):
        sin_productos = self.confirmar()
        self.assertContains(sin_productos, "La venta no tiene productos")
        self.agregar("7750000000062")
        casos = [
            ({"numero": ""}, "Ingrese el número de documento del cliente."),
            ({"numero": "123"}, "El DNI debe tener 8 dígitos."),
            ({"tipo": "RUC", "numero": "2060"}, "El RUC debe tener 11 dígitos."),
            ({"numero": "70000099", "nombre": ""}, "Ingrese el nombre del cliente nuevo."),
        ]
        for cambio, mensaje in casos:
            with self.subTest(mensaje=mensaje):
                self.assertContains(self.confirmar(**cambio), mensaje)
        self.assertFalse(ComprobanteVenta.objects.exists())
        self.assertEqual(self.stock(self.kart), 5)
        self.assertEqual(Cliente.objects.count(), 1)

    def test_cus12_concurrencia_al_confirmar_se_vuelve_a_verificar(self):
        # El vendedor arma su venta con la última unidad, pero otro vendedor la vende antes de que confirme.
        self.agregar("7750000000116", 1)
        otro = crear_usuario(Rol.VENDEDOR, self.trujillo, username="otro.vendedor")
        services.registrar_venta(otro, {"tipo": "DNI", "numero": "72345678"},
                                 [{"producto_id": self.dualsense.pk, "cantidad": 1}])
        respuesta = self.confirmar(numero="70000099", nombre="Cliente Nuevo")
        self.assertContains(respuesta, "Stock insuficiente de «Control DualSense»")
        self.assertEqual(ComprobanteVenta.objects.count(), 1)                          # solo la del otro vendedor
        self.assertFalse(Cliente.objects.filter(numero_documento="70000099").exists())  # todo o nada (RNF08)
        self.assertEqual(self.stock(self.dualsense), 0)

    def test_cus12_la_sede_es_siempre_la_del_vendedor(self):
        self.agregar("7750000000062", 1)
        self.client.post(U["venta_confirmar"], {"tipo_documento": "DNI", "numero_documento": "72345678",
                                                "sede": self.chiclayo.pk})
        self.assertEqual(ComprobanteVenta.objects.get().sede, self.trujillo)

    def test_cus12_servicio_rechaza_stock_insuficiente_sin_guardar(self):
        with self.assertRaises(StockInsuficiente):
            services.registrar_venta(self.vendedor, {"tipo": "DNI", "numero": "72345678"},
                                     [{"producto_id": self.kart.pk, "cantidad": 1},
                                      {"producto_id": self.dualsense.pk, "cantidad": 3}])
        self.assertFalse(ComprobanteVenta.objects.exists())
        self.assertEqual(self.stock(self.kart), 5)   # el primer producto también se deshizo


class Cus13ComprobanteTest(BaseVenta):
    def setUp(self):
        super().setUp()
        self.comprobante = services.registrar_venta(self.vendedor, {"tipo": "DNI", "numero": "72345678"},
                                                    [{"producto_id": self.kart.pk, "cantidad": 2}])

    def test_cus13_pantalla_del_comprobante(self):
        respuesta = self.client.get(reverse("ventas:comprobante", args=[self.comprobante.pk]))
        for texto in (self.comprobante.numero, "Ana Torres", "Mario Kart 8 Deluxe", "S/ 499.80", "Imprimir", "Descargar PDF"):
            self.assertContains(respuesta, texto)

    def test_cus13_pdf(self):
        respuesta = self.client.get(reverse("ventas:comprobante_pdf", args=[self.comprobante.pk]))
        self.assertEqual(respuesta["Content-Type"], "application/pdf")
        self.assertIn(f'filename="{self.comprobante.numero}.pdf"', respuesta["Content-Disposition"])
        self.assertTrue(respuesta.content.startswith(b"%PDF"))

    def test_cus13_vendedor_de_otra_sede_no_ve_el_comprobante(self):
        self.client.force_login(crear_usuario(Rol.VENDEDOR, self.chiclayo, username="vend.cix"))
        self.assertEqual(self.client.get(reverse("ventas:comprobante", args=[self.comprobante.pk])).status_code, 404)
