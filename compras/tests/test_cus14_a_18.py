"""E7 - CUS14 Alertas, CUS15 Solicitud, CUS16 Generar orden (básico, 4.1, 7.1, 8.1), CUS17 y CUS18."""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from compras import services
from compras.models import EstadoOrden, EstadoSolicitud, NotaRecepcion, OrdenCompra, Proveedor, SolicitudReposicion
from core.models import Rol
from core.tests.ayudantes import crear_categoria, crear_producto, crear_sede, crear_usuario
from inventario import services as inventario
from inventario.models import MotivoAjuste, TipoMovimiento as T

U = {n: reverse(f"compras:{n}") for n in ("orden_nueva", "orden_elegir", "orden_agregar_solicitudes",
                                          "orden_agregar_producto", "orden_generar", "orden_cancelar",
                                          "orden_actualizar", "ordenes", "solicitudes")}


class BaseCompras(TestCase):
    def setUp(self):
        self.trujillo = crear_sede("TRU", "Trujillo")
        self.chiclayo = crear_sede("CIX", "Chiclayo")
        categoria = crear_categoria()
        self.halo = crear_producto("7750000000031", categoria, nombre="Halo Infinite", stock_minimo=3, costo=Decimal("100.00"))
        self.joycon = crear_producto("7750000000130", categoria, nombre="Joy-Con par Neón", stock_minimo=4, costo=Decimal("270.00"))
        self.forza = crear_producto("7750000000048", categoria, nombre="Forza Horizon 5", stock_minimo=3, costo=Decimal("120.00"))
        self.alm_tru = crear_usuario(Rol.ALMACENERO, self.trujillo, username="alm.tru")
        self.alm_cix = crear_usuario(Rol.ALMACENERO, self.chiclayo, username="alm.cix")
        self.compras = crear_usuario(Rol.COMPRAS)
        self.proveedor = Proveedor.objects.create(ruc="20601111111", razon_social="Distribuidora Andina S.A.C.")
        for almacenero, producto, cantidad in ((self.alm_tru, self.halo, 2), (self.alm_tru, self.forza, 9),
                                               (self.alm_cix, self.joycon, 1)):
            inventario.registrar_ajuste(almacenero, producto, T.AJUSTE_POSITIVO, cantidad, MotivoAjuste.INVENTARIO_INICIAL)

    def solicitud(self, almacenero, producto, cantidad):
        return services.registrar_solicitud(almacenero, producto, cantidad)


class Cus14AlertasTest(BaseCompras):
    def test_cus14_almacenero_ve_su_sede_y_compras_todas(self):
        self.client.force_login(self.alm_tru)
        alertas = self.client.get(reverse("inventario:alertas")).context["alertas"]
        self.assertEqual([(a["producto"], a["sede"]) for a in alertas], [(self.halo, self.trujillo)])  # Forza 9 > 3: no
        self.assertEqual(alertas[0]["sugerido"], 4)   # 2 × 3 - 2
        self.client.force_login(self.compras)
        alertas = self.client.get(reverse("inventario:alertas")).context["alertas"]
        self.assertEqual({a["producto"] for a in alertas}, {self.halo, self.joycon})
        solo_cix = self.client.get(reverse("inventario:alertas"), {"sede": self.chiclayo.pk}).context["alertas"]
        self.assertEqual([a["producto"] for a in solo_cix], [self.joycon])

    def test_cus14_indica_si_ya_hay_solicitud_pendiente(self):
        solicitud = self.solicitud(self.alm_tru, self.halo, 5)
        self.client.force_login(self.alm_tru)
        respuesta = self.client.get(reverse("inventario:alertas"))
        self.assertEqual(respuesta.context["alertas"][0]["solicitud"], solicitud)
        self.assertNotContains(respuesta, "Solicitar reposición")

    def orden_de_halo(self, cantidad=10):
        # Halo en Trujillo: stock 2, mínimo 3.
        solicitud = self.solicitud(self.alm_tru, self.halo, cantidad)
        return services.generar_orden(self.compras, self.proveedor, self.trujillo,
                                      [{"producto_id": self.halo.pk, "cantidad": cantidad, "costo": "100.00",
                                        "solicitudes": [solicitud.pk]}])

    def test_cus14_lo_que_viene_alcanza_el_minimo_queda_cubierta(self):
        # RN17: 2 en el estante + 10 en camino = 12 > 3. La alerta dice que viene en esa orden y no ofrece pedir.
        orden = self.orden_de_halo(10)
        self.client.force_login(self.alm_tru)
        respuesta = self.client.get(reverse("inventario:alertas"))
        alerta = respuesta.context["alertas"][0]
        self.assertEqual((alerta["solicitud"], alerta["ordenes"], alerta["en_camino"], alerta["cubierta"]),
                         (None, [orden.numero], 10, True))
        self.assertContains(respuesta, "En orden de compra")
        self.assertContains(respuesta, "Llegan 10")
        self.assertContains(respuesta, "Llega con la recepción")
        self.assertNotContains(respuesta, "Sin solicitar")
        self.assertNotContains(respuesta, "Solicitar reposición")

    def test_cus14_lo_que_viene_no_alcanza_sugiere_solo_la_diferencia(self):
        # 2 en el estante + 1 en camino = 3, que no supera el mínimo 3: se puede pedir la diferencia
        # para llegar al doble del mínimo (6 - 3 = 3), no los 4 que se sugerirían sin contar lo que viene.
        self.orden_de_halo(1)
        self.client.force_login(self.alm_tru)
        respuesta = self.client.get(reverse("inventario:alertas"))
        alerta = respuesta.context["alertas"][0]
        self.assertEqual((alerta["cubierta"], alerta["en_camino"], alerta["sugerido"]), (False, 1, 3))
        self.assertContains(respuesta, "no alcanza el mínimo")
        self.assertContains(respuesta, "Solicitar reposición")

    def test_cus14_orden_anulada_ya_no_cuenta(self):
        # Al anular, la solicitud vuelve a «Pendiente» (CUS18) y ya no hay nada en camino.
        orden = self.orden_de_halo()
        services.anular_orden(self.compras, orden)
        self.assertEqual(services.en_camino_de(self.halo, self.trujillo)["cantidad"], 0)
        self.client.force_login(self.alm_tru)
        alerta = self.client.get(reverse("inventario:alertas")).context["alertas"][0]
        self.assertEqual(alerta["ordenes"], [])
        self.assertEqual(alerta["solicitud"].estado, EstadoSolicitud.PENDIENTE)


class Cus15SolicitudTest(BaseCompras):
    def test_cus15_registra_pendiente_con_numero(self):
        self.client.force_login(self.alm_tru)
        respuesta = self.client.post(U["solicitudes"], {"producto": self.halo.pk, "cantidad": 6}, follow=True)
        solicitud = SolicitudReposicion.objects.get()
        self.assertContains(respuesta, f"Solicitud {solicitud.numero} registrada")
        self.assertEqual((solicitud.estado, solicitud.sede, solicitud.cantidad_solicitada, solicitud.solicitante),
                         (EstadoSolicitud.PENDIENTE, self.trujillo, 6, self.alm_tru))
        self.assertTrue(solicitud.numero.startswith("SR-"))

    def generar_orden_halo(self, cantidad):
        solicitud = self.solicitud(self.alm_tru, self.halo, cantidad)
        return services.generar_orden(self.compras, self.proveedor, self.trujillo,
                                      [{"producto_id": self.halo.pk, "cantidad": cantidad, "costo": "100.00",
                                        "solicitudes": [solicitud.pk]}])

    def test_cus15_no_pide_si_lo_que_viene_alcanza_el_minimo(self):
        orden = self.generar_orden_halo(10)                    # 2 + 10 > 3
        self.client.force_login(self.alm_tru)
        respuesta = self.client.post(U["solicitudes"], {"producto": self.halo.pk, "cantidad": 3})
        error = respuesta.context["formulario"].errors["cantidad"][0]
        self.assertIn(f"ya viene en la orden de compra {orden.numero} (10 unid.)", error)
        self.assertIn("supera su stock mínimo (3)", error)
        self.assertEqual(SolicitudReposicion.objects.count(), 1)
        # En otra sede sí se puede pedir: la orden es solo para Trujillo.
        self.assertEqual(services.registrar_solicitud(self.alm_cix, self.halo, 3).sede, self.chiclayo)

    def test_cus15_si_lo_que_viene_no_alcanza_si_deja_pedir(self):
        self.generar_orden_halo(1)                             # 2 + 1 = 3, no supera el mínimo 3
        nueva = services.registrar_solicitud(self.alm_tru, self.halo, 3)
        self.assertEqual(nueva.estado, EstadoSolicitud.PENDIENTE)

    def test_cus15_recepcion_parcial_cuenta_solo_lo_que_falta_llegar(self):
        orden = self.generar_orden_halo(4)
        detalle = orden.detalles.get()
        services.registrar_recepcion(self.alm_tru, orden, {detalle.pk: 3}, "T001-1")   # llegan 3 de 4
        self.assertEqual(services.en_camino_de(self.halo, self.trujillo), {"cantidad": 1, "ordenes": [orden.numero]})

    def test_cus15_no_duplica_pendiente_y_valida_cantidad(self):
        self.client.force_login(self.alm_tru)
        self.client.post(U["solicitudes"], {"producto": self.halo.pk, "cantidad": 6})
        repetida = self.client.post(U["solicitudes"], {"producto": self.halo.pk, "cantidad": 2})
        self.assertIn("Ya hay una solicitud pendiente", repetida.context["formulario"].errors["cantidad"][0])
        cero = self.client.post(U["solicitudes"], {"producto": self.forza.pk, "cantidad": 0})
        self.assertTrue(cero.context["formulario"].errors.get("cantidad"))
        self.assertEqual(SolicitudReposicion.objects.count(), 1)

    def test_cus15_cada_almacenero_ve_solo_su_sede(self):
        self.solicitud(self.alm_cix, self.joycon, 8)
        self.client.force_login(self.alm_tru)
        self.assertEqual(len(self.client.get(U["solicitudes"]).context["lista"]), 0)


class Cus16GenerarOrdenTest(BaseCompras):
    def setUp(self):
        super().setUp()
        self.sol_halo = self.solicitud(self.alm_tru, self.halo, 10)
        self.sol_joycon = self.solicitud(self.alm_cix, self.joycon, 8)
        self.client.force_login(self.compras)

    def elegir(self, sede=None):
        return self.client.post(U["orden_elegir"], {"proveedor": self.proveedor.pk, "sede": (sede or self.trujillo).pk})

    def items(self):
        return self.client.session["orden_borrador"]["items"]

    def test_cus16_basico_con_solicitudes_y_producto_directo(self):
        self.elegir()
        pantalla = self.client.get(U["orden_nueva"])
        self.assertEqual(list(pantalla.context["solicitudes"]), [self.sol_halo])        # solo las de su sede
        self.client.post(U["orden_agregar_solicitudes"], {"solicitudes": [self.sol_halo.pk]})
        self.assertEqual(self.items()[0]["cantidad"], 10)                                # la solicitada
        self.assertEqual(self.items()[0]["costo"], "100.00")                             # el costo del producto
        self.client.post(U["orden_agregar_producto"], {"texto": "7750000000048", "cantidad": 4, "costo": "115.50"})
        respuesta = self.client.post(U["orden_generar"], {f"cantidad_{self.halo.pk}": 12, f"costo_{self.halo.pk}": "98.00",
                                                          f"cantidad_{self.forza.pk}": 4, f"costo_{self.forza.pk}": "115.50"},
                                     follow=True)
        orden = OrdenCompra.objects.get()
        self.assertRedirects(respuesta, reverse("compras:orden_detalle", args=[orden.pk]))
        self.assertContains(respuesta, f"Orden {orden.numero} generada")
        self.assertEqual((orden.estado, orden.numero), (EstadoOrden.EMITIDA, f"OC-{orden.pk:06d}"))
        self.assertEqual(orden.total, Decimal("1638.00"))          # 12 × 98 + 4 × 115.50 (cantidad y costo editados)
        self.assertEqual(orden.detalles.count(), 2)
        self.sol_halo.refresh_from_db()
        self.assertEqual((self.sol_halo.estado, self.sol_halo.orden_compra), (EstadoSolicitud.ATENDIDA, orden))
        self.sol_joycon.refresh_from_db()
        self.assertEqual(self.sol_joycon.estado, EstadoSolicitud.PENDIENTE)              # otra sede: no se toca
        self.assertNotIn("orden_borrador", self.client.session)

    def test_cus16_mismo_producto_dos_veces_se_suma(self):
        self.elegir()
        self.client.post(U["orden_agregar_solicitudes"], {"solicitudes": [self.sol_halo.pk]})
        self.client.post(U["orden_agregar_producto"], {"texto": "7750000000031", "cantidad": 3, "costo": ""})
        self.assertEqual(len(self.items()), 1)
        self.assertEqual(self.items()[0]["cantidad"], 13)

    def test_cus16_lo_editado_no_se_pierde_al_quitar_o_agregar(self):
        self.elegir()
        self.client.post(U["orden_agregar_solicitudes"], {"solicitudes": [self.sol_halo.pk]})
        self.client.post(U["orden_agregar_producto"], {"texto": "7750000000048", "cantidad": 2, "costo": "120",
                                                       f"cantidad_{self.halo.pk}": 15, f"costo_{self.halo.pk}": "95.50"})
        halo = next(i for i in self.items() if i["producto_id"] == self.halo.pk)
        self.assertEqual((halo["cantidad"], halo["costo"]), (15, "95.50"))
        self.client.post(reverse("compras:orden_quitar", args=[self.forza.pk]),
                         {f"cantidad_{self.halo.pk}": 18, f"costo_{self.halo.pk}": "95.50"})
        self.assertEqual([(i["producto_id"], i["cantidad"]) for i in self.items()], [(self.halo.pk, 18)])

    def test_cus16_fa41_sin_solicitudes_pendientes(self):
        SolicitudReposicion.objects.filter(sede=self.trujillo).delete()
        self.elegir()
        respuesta = self.client.get(U["orden_nueva"])
        self.assertContains(respuesta, "No hay solicitudes pendientes en Trujillo")
        self.client.post(U["orden_agregar_producto"], {"texto": "7750000000048", "cantidad": 5, "costo": ""})
        self.client.post(U["orden_generar"], {})
        self.assertEqual(OrdenCompra.objects.get().detalles.get().cantidad, 5)

    def test_cus16_fa71_cancelar_no_registra_y_solicitudes_siguen_pendientes(self):
        self.elegir()
        self.client.post(U["orden_agregar_solicitudes"], {"solicitudes": [self.sol_halo.pk]})
        respuesta = self.client.post(U["orden_cancelar"], follow=True)
        self.assertContains(respuesta, "Orden cancelada")
        self.assertFalse(OrdenCompra.objects.exists())
        self.sol_halo.refresh_from_db()
        self.assertEqual(self.sol_halo.estado, EstadoSolicitud.PENDIENTE)
        self.assertNotIn("orden_borrador", self.client.session)

    def test_cus16_fa81_orden_no_valida(self):
        self.elegir()
        sin_productos = self.client.post(U["orden_generar"], {})
        self.assertContains(sin_productos, "La orden no tiene productos")
        self.client.post(U["orden_agregar_producto"], {"texto": "7750000000048", "cantidad": 2, "costo": "120"})
        for cambio, mensaje in (({f"cantidad_{self.forza.pk}": 0, f"costo_{self.forza.pk}": "120"}, "cantidades"),
                                ({f"cantidad_{self.forza.pk}": 2, f"costo_{self.forza.pk}": "0"}, "costo unitario")):
            with self.subTest(mensaje=mensaje):
                self.assertContains(self.client.post(U["orden_generar"], cambio), mensaje)
        costo_cero = self.client.post(U["orden_agregar_producto"], {"texto": "7750000000031", "cantidad": 1, "costo": "0"})
        self.assertTrue(costo_cero.context["form_producto"].errors.get("costo"))
        self.assertFalse(OrdenCompra.objects.exists())

    def test_cus16_cambiar_de_sede_quita_las_solicitudes_de_la_otra(self):
        self.elegir()
        self.client.post(U["orden_agregar_solicitudes"], {"solicitudes": [self.sol_halo.pk]})
        self.elegir(self.chiclayo)
        self.assertEqual(self.items()[0]["solicitudes"], [])
        self.client.post(U["orden_generar"], {})
        self.sol_halo.refresh_from_db()
        self.assertEqual(self.sol_halo.estado, EstadoSolicitud.PENDIENTE)

    def test_cus16_solicitud_ya_atendida_por_otra_orden_se_rechaza(self):
        borrador = {"items": [{"producto_id": self.halo.pk, "cantidad": 10, "costo": "100.00", "solicitudes": [self.sol_halo.pk]}]}
        services.generar_orden(self.compras, self.proveedor, self.trujillo, borrador["items"])
        with self.assertRaisesMessage(Exception, "ya no está pendiente"):
            services.generar_orden(self.compras, self.proveedor, self.trujillo, borrador["items"])
        self.assertEqual(OrdenCompra.objects.count(), 1)

    def test_cus16_proveedor_inactivo_no_se_ofrece(self):
        self.proveedor.activo = False
        self.proveedor.save()
        respuesta = self.elegir()
        self.assertTrue(respuesta.context["encabezado"].errors.get("proveedor"))


class Cus17y18OrdenesTest(BaseCompras):
    def setUp(self):
        super().setUp()
        self.sol = self.solicitud(self.alm_tru, self.halo, 10)
        self.orden = services.generar_orden(self.compras, self.proveedor, self.trujillo, [
            {"producto_id": self.halo.pk, "cantidad": 10, "costo": "100.00", "solicitudes": [self.sol.pk]}])
        self.client.force_login(self.compras)

    def test_cus17_listado_filtros_detalle_y_pdf(self):
        self.assertContains(self.client.get(U["ordenes"]), self.orden.numero)
        self.assertEqual(len(self.client.get(U["ordenes"], {"estado": "ANULADA"}).context["filas"]), 0)
        detalle = self.client.get(reverse("compras:orden_detalle", args=[self.orden.pk]))
        for texto in (self.orden.numero, "Halo Infinite", "S/ 1,000.00", self.sol.numero, "Anular"):
            self.assertContains(detalle, texto)
        pdf = self.client.get(reverse("compras:orden_pdf", args=[self.orden.pk]))
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_cus18_anular_devuelve_solicitudes_a_pendiente(self):
        url = reverse("compras:orden_anular", args=[self.orden.pk])
        self.assertContains(self.client.get(url), "¿Anular la orden")       # primero confirma
        respuesta = self.client.post(url, follow=True)
        self.assertContains(respuesta, "anulada")
        self.orden.refresh_from_db()
        self.sol.refresh_from_db()
        self.assertEqual(self.orden.estado, EstadoOrden.ANULADA)
        self.assertEqual((self.sol.estado, self.sol.orden_compra), (EstadoSolicitud.PENDIENTE, None))

    def test_cus18_no_se_anula_con_recepciones_ni_dos_veces(self):
        NotaRecepcion.objects.create(orden_compra=self.orden, guia_remision="T001-123", almacenero=self.alm_tru)
        self.client.post(reverse("compras:orden_anular", args=[self.orden.pk]))
        self.orden.refresh_from_db()
        self.assertEqual(self.orden.estado, EstadoOrden.EMITIDA)
        NotaRecepcion.objects.all().delete()
        services.anular_orden(self.compras, self.orden)
        with self.assertRaisesMessage(Exception, "no se puede anular"):
            services.anular_orden(self.compras, self.orden)
