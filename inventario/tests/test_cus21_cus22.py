"""E9 – CUS21 Registrar transferencia (básico, 5.1, 6.1, 6.2, 7.1) y CUS22 Confirmar recepción."""

from django.test import TestCase
from django.urls import reverse

from core.errores import ErrorDeNegocio, StockInsuficiente
from core.models import Rol
from core.tests.ayudantes import crear_categoria, crear_producto, crear_sede, crear_usuario
from inventario import services
from inventario.models import EstadoTransferencia, MotivoAjuste, MovimientoInventario, TipoMovimiento as T, Transferencia

U = {n: reverse(f"inventario:{n}") for n in ("transferencias", "transferencia_nueva", "transferencia_agregar",
                                             "transferencia_registrar", "transferencia_cancelar")}


class BaseTransferencia(TestCase):
    def setUp(self):
        self.trujillo = crear_sede("TRU", "Trujillo")
        self.chiclayo = crear_sede("CIX", "Chiclayo")
        categoria = crear_categoria()
        self.funko = crear_producto("7750000000154", categoria, nombre="Funko Pop! Kratos")
        self.amiibo = crear_producto("7750000000161", categoria, nombre="Figura amiibo Link")
        self.alm_tru = crear_usuario(Rol.ALMACENERO, self.trujillo, username="alm.tru")
        self.alm_cix = crear_usuario(Rol.ALMACENERO, self.chiclayo, username="alm.cix")
        for producto, cantidad in ((self.funko, 12), (self.amiibo, 3)):
            services.registrar_ajuste(self.alm_tru, producto, T.AJUSTE_POSITIVO, cantidad, MotivoAjuste.INVENTARIO_INICIAL)
        self.client.force_login(self.alm_tru)

    def agregar(self, texto, cantidad, **extra):
        return self.client.post(U["transferencia_agregar"], {"texto": texto, "cantidad": cantidad, **extra}, follow=True)

    def registrar(self, destino=None):
        return self.client.post(U["transferencia_registrar"],
                                {"sede_destino": destino.pk if destino else ""}, follow=True)

    def stock(self, producto, sede):
        return services.stock_en_sede(producto, sede)


class Cus21RegistrarTransferenciaTest(BaseTransferencia):
    def test_cus21_basico_envia_y_descuenta_en_origen(self):
        destinos = list(self.client.get(U["transferencia_nueva"]).context["form_envio"].fields["sede_destino"].queryset)
        self.assertEqual(destinos, [self.chiclayo])                             # nunca la propia sede
        self.agregar("7750000000154", 5)
        self.agregar("7750000000161", 2)
        respuesta = self.registrar(self.chiclayo)
        transferencia = Transferencia.objects.get()
        self.assertRedirects(respuesta, reverse("inventario:transferencia_detalle", args=[transferencia.pk]))
        self.assertContains(respuesta, f"Transferencia {transferencia.numero} enviada a Chiclayo")
        self.assertEqual((transferencia.numero, transferencia.estado), (f"TR-{transferencia.pk:06d}", EstadoTransferencia.ENVIADA))
        self.assertEqual((transferencia.sede_origen, transferencia.sede_destino, transferencia.usuario_envio),
                         (self.trujillo, self.chiclayo, self.alm_tru))
        self.assertEqual((self.stock(self.funko, self.trujillo), self.stock(self.amiibo, self.trujillo)), (7, 1))
        self.assertEqual(self.stock(self.funko, self.chiclayo), 0)              # aún no entra al destino
        salidas = MovimientoInventario.objects.filter(tipo=T.SALIDA_TRANSFERENCIA)
        self.assertEqual(salidas.count(), 2)
        self.assertTrue(all(m.documento_referencia == transferencia.numero for m in salidas))
        self.assertNotIn("transferencia_borrador", self.client.session)

    def test_cus21_fa51_stock_insuficiente(self):
        respuesta = self.agregar("7750000000161", 4)
        self.assertContains(respuesta, "Stock insuficiente de «Figura amiibo Link»: hay 3 en Trujillo.")
        self.agregar("7750000000161", 2)
        self.assertContains(self.agregar("7750000000161", 2), "y ya hay 2 en este envío")
        self.assertEqual(respuesta.context["detalle"], [])

    def test_cus21_fa61_quitar_producto(self):
        self.agregar("7750000000154", 1)
        self.agregar("7750000000161", 1)
        respuesta = self.client.post(reverse("inventario:transferencia_quitar", args=[self.funko.pk]), follow=True)
        self.assertEqual([l["producto"] for l in respuesta.context["detalle"]], [self.amiibo])

    def test_cus21_la_sede_de_destino_no_se_pierde_al_agregar(self):
        self.client.post(reverse("inventario:transferencia_destino"), {"sede_destino": self.chiclayo.pk})
        self.agregar("7750000000154", 1)
        formulario = self.client.get(U["transferencia_nueva"]).context["form_envio"]
        self.assertEqual(formulario.initial["sede_destino"], self.chiclayo.pk)

    def test_cus21_fa62_cancelar_no_registra(self):
        self.agregar("7750000000154", 3)
        self.assertContains(self.client.post(U["transferencia_cancelar"], follow=True), "Transferencia cancelada")
        self.assertFalse(Transferencia.objects.exists())
        self.assertEqual(self.stock(self.funko, self.trujillo), 12)

    def test_cus21_fa71_transferencia_no_valida(self):
        self.assertContains(self.registrar(self.chiclayo), "La transferencia no tiene productos")
        self.agregar("7750000000154", 1)
        self.assertContains(self.registrar(None), "Seleccione la sede de destino.")
        with self.assertRaisesMessage(ErrorDeNegocio, "distinta a la de origen"):
            services.registrar_transferencia(self.alm_tru, self.trujillo, [{"producto_id": self.funko.pk, "cantidad": 1}])
        self.assertFalse(Transferencia.objects.exists())

    def test_cus21_al_registrar_se_vuelve_a_verificar_el_stock(self):
        self.agregar("7750000000161", 3)
        services.registrar_ajuste(self.alm_tru, self.amiibo, T.AJUSTE_NEGATIVO, 2, MotivoAjuste.PRODUCTO_DANADO)
        self.assertContains(self.registrar(self.chiclayo), "Stock insuficiente de «Figura amiibo Link»")
        self.assertFalse(Transferencia.objects.exists())
        self.assertEqual(self.stock(self.amiibo, self.trujillo), 1)


class Cus22ConfirmarRecepcionTest(BaseTransferencia):
    def setUp(self):
        super().setUp()
        self.transferencia = services.registrar_transferencia(
            self.alm_tru, self.chiclayo, [{"producto_id": self.funko.pk, "cantidad": 5}])
        self.url = reverse("inventario:transferencia_confirmar", args=[self.transferencia.pk])

    def test_cus22_destino_confirma_y_entra_el_stock(self):
        self.client.force_login(self.alm_cix)
        self.assertEqual(list(self.client.get(U["transferencias"]).context["por_recibir"]), [self.transferencia])
        detalle = self.client.get(reverse("inventario:transferencia_detalle", args=[self.transferencia.pk]))
        self.assertContains(detalle, "Confirmar recepción")
        respuesta = self.client.post(self.url, follow=True)
        self.assertContains(respuesta, f"Transferencia {self.transferencia.numero} recibida")
        self.transferencia.refresh_from_db()
        self.assertEqual((self.transferencia.estado, self.transferencia.usuario_recepcion),
                         (EstadoTransferencia.RECIBIDA, self.alm_cix))
        self.assertIsNotNone(self.transferencia.fecha_recepcion)
        self.assertEqual(self.stock(self.funko, self.chiclayo), 5)
        entrada = MovimientoInventario.objects.get(tipo=T.ENTRADA_TRANSFERENCIA)
        self.assertEqual((entrada.sede, entrada.documento_referencia), (self.chiclayo, self.transferencia.numero))

    def test_cus22_origen_no_puede_confirmar_ni_se_confirma_dos_veces(self):
        self.assertNotContains(self.client.get(reverse("inventario:transferencia_detalle", args=[self.transferencia.pk])),
                               "Confirmar recepción")
        self.client.post(self.url)
        self.transferencia.refresh_from_db()
        self.assertEqual(self.transferencia.estado, EstadoTransferencia.ENVIADA)
        services.confirmar_recepcion_transferencia(self.alm_cix, self.transferencia)
        with self.assertRaises(ErrorDeNegocio):
            services.confirmar_recepcion_transferencia(self.alm_cix, self.transferencia)
        self.assertEqual(self.stock(self.funko, self.chiclayo), 5)

    def test_cus22_otra_sede_no_ve_la_transferencia(self):
        piura = crear_sede("PIU", "Piura")
        self.client.force_login(crear_usuario(Rol.ALMACENERO, piura, username="alm.piu"))
        self.assertEqual(self.client.get(reverse("inventario:transferencia_detalle", args=[self.transferencia.pk])).status_code, 404)
