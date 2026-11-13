"""E5 – CUS20 Registrar ajuste de inventario (básico, 6.1, 6.2) y CUS23 Consultar movimientos."""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.errores import DatosNoValidos, StockInsuficiente
from core.models import Rol
from core.tests.ayudantes import crear_producto, crear_sede, crear_usuario
from inventario import services
from inventario.models import MotivoAjuste as M, MovimientoInventario, TipoMovimiento as T

URL_AJUSTE = reverse("inventario:ajuste")
URL_MOV = reverse("inventario:movimientos")


class Cus20RegistrarAjusteTest(TestCase):
    def setUp(self):
        self.trujillo = crear_sede("TRU", "Trujillo")
        self.chiclayo = crear_sede("CIX", "Chiclayo")
        self.producto = crear_producto("7750000000062", nombre="Mario Kart 8 Deluxe", stock_minimo=5)
        self.almacenero = crear_usuario(Rol.ALMACENERO, self.trujillo)
        self.client.force_login(self.almacenero)

    def ajustar(self, tipo, cantidad, motivo, producto=None):
        return self.client.post(URL_AJUSTE, {"producto": (producto or self.producto).pk, "tipo": tipo,
                                             "cantidad": cantidad, "motivo": motivo}, follow=True)

    def stock(self, sede=None):
        return services.stock_en_sede(self.producto, sede or self.trujillo)

    def test_cus20_basico_positivo_inventario_inicial(self):
        respuesta = self.ajustar(T.AJUSTE_POSITIVO, 12, M.INVENTARIO_INICIAL)
        self.assertContains(respuesta, "Ajuste registrado. Nuevo stock de «Mario Kart 8 Deluxe» en Trujillo: 12.")
        self.assertEqual(self.stock(), 12)
        movimiento = MovimientoInventario.objects.get()
        self.assertEqual((movimiento.tipo, movimiento.motivo, movimiento.documento_referencia, movimiento.usuario),
                         (T.AJUSTE_POSITIVO, M.INVENTARIO_INICIAL, "AJUSTE", self.almacenero))

    def test_cus20_basico_negativo_merma(self):
        self.ajustar(T.AJUSTE_POSITIVO, 10, M.INVENTARIO_INICIAL)
        self.ajustar(T.AJUSTE_NEGATIVO, 3, M.MERMA)
        self.assertEqual(self.stock(), 7)
        self.assertEqual(MovimientoInventario.objects.first().stock_resultante, 7)

    def test_cus20_siempre_en_la_sede_del_almacenero(self):
        # RN14: aunque se envíe otra sede, el ajuste va a la sede del usuario.
        self.client.post(URL_AJUSTE, {"producto": self.producto.pk, "tipo": T.AJUSTE_POSITIVO, "cantidad": 4,
                                      "motivo": M.INVENTARIO_INICIAL, "sede": self.chiclayo.pk})
        self.assertEqual(self.stock(), 4)
        self.assertEqual(self.stock(self.chiclayo), 0)

    def test_cus20_fa61_datos_no_validos(self):
        casos = [
            ({"cantidad": 0}, "cantidad"),
            ({"cantidad": "dos"}, "cantidad"),
            ({"motivo": ""}, "motivo"),
            ({"tipo": "OTRO"}, "tipo"),
            ({"tipo": T.AJUSTE_NEGATIVO, "motivo": M.INVENTARIO_INICIAL}, "motivo"),   # inicial solo positivo
            ({"tipo": T.AJUSTE_POSITIVO, "motivo": M.MERMA}, "motivo"),                # merma solo negativa
            ({"tipo": T.AJUSTE_POSITIVO, "motivo": M.PERDIDA}, "motivo"),
        ]
        for cambio, campo in casos:
            with self.subTest(cambio=cambio):
                datos = {"producto": self.producto.pk, "tipo": T.AJUSTE_POSITIVO, "cantidad": 5,
                         "motivo": M.INVENTARIO_INICIAL, **cambio}
                respuesta = self.client.post(URL_AJUSTE, datos)
                self.assertEqual(respuesta.status_code, 200)
                self.assertTrue(respuesta.context["formulario"].errors.get(campo), campo)
        self.assertFalse(MovimientoInventario.objects.exists())

    def test_cus20_fa61_diferencia_de_conteo_admite_los_dos_tipos(self):
        self.ajustar(T.AJUSTE_POSITIVO, 5, M.DIFERENCIA_CONTEO)
        self.ajustar(T.AJUSTE_NEGATIVO, 2, M.DIFERENCIA_CONTEO)
        self.assertEqual(self.stock(), 3)

    def test_cus20_fa62_ajuste_mayor_al_stock(self):
        self.ajustar(T.AJUSTE_POSITIVO, 2, M.INVENTARIO_INICIAL)
        respuesta = self.client.post(URL_AJUSTE, {"producto": self.producto.pk, "tipo": T.AJUSTE_NEGATIVO,
                                                  "cantidad": 3, "motivo": M.PRODUCTO_DANADO})
        self.assertEqual(respuesta.context["formulario"].errors["cantidad"],
                         ["El ajuste supera el stock actual: hay 2 unidades en Trujillo."])
        self.assertEqual(self.stock(), 2)
        self.assertEqual(MovimientoInventario.objects.count(), 1)

    def test_cus20_servicio_rechaza_producto_inactivo_y_usuario_sin_sede(self):
        self.producto.activo = False
        self.producto.save()
        with self.assertRaises(DatosNoValidos):
            services.registrar_ajuste(self.almacenero, self.producto, T.AJUSTE_POSITIVO, 1, M.INVENTARIO_INICIAL)
        self.producto.activo = True
        self.producto.save()
        with self.assertRaises(DatosNoValidos):
            services.registrar_ajuste(crear_usuario(Rol.ADMINISTRADOR), self.producto, T.AJUSTE_POSITIVO, 1,
                                      M.INVENTARIO_INICIAL)
        with self.assertRaises(StockInsuficiente):
            services.registrar_ajuste(self.almacenero, self.producto, T.AJUSTE_NEGATIVO, 1, M.PERDIDA)

    def test_cus20_buscar_producto_por_codigo_nombre_y_no_encontrado(self):
        crear_producto("7750000000208", self.producto.categoria, nombre="Mochila Super Mario")
        uno = self.client.get(URL_AJUSTE, {"texto": "7750000000062"})
        self.assertEqual(uno.context["producto"], self.producto)          # una coincidencia: se elige sola
        self.assertContains(uno, "Stock en tu sede")
        varios = self.client.get(URL_AJUSTE, {"texto": "mario"})
        self.assertIsNone(varios.context["producto"])
        self.assertEqual(len(varios.context["coincidencias"]), 2)
        self.assertContains(self.client.get(URL_AJUSTE, {"texto": "zelda"}), "Producto no encontrado")


class Cus23ConsultarMovimientosTest(TestCase):
    def setUp(self):
        self.trujillo = crear_sede("TRU", "Trujillo")
        self.chiclayo = crear_sede("CIX", "Chiclayo")
        self.producto = crear_producto("7750000000017", nombre="God of War Ragnarök")
        self.alm_tru = crear_usuario(Rol.ALMACENERO, self.trujillo, username="alm.tru")
        self.alm_cix = crear_usuario(Rol.ALMACENERO, self.chiclayo, username="alm.cix")
        self.admin = crear_usuario(Rol.ADMINISTRADOR)
        services.registrar_ajuste(self.alm_tru, self.producto, T.AJUSTE_POSITIVO, 8, M.INVENTARIO_INICIAL)
        services.registrar_ajuste(self.alm_tru, self.producto, T.AJUSTE_NEGATIVO, 1, M.MERMA)
        services.registrar_ajuste(self.alm_cix, self.producto, T.AJUSTE_POSITIVO, 5, M.INVENTARIO_INICIAL)

    def movimientos(self, usuario, **filtros):
        self.client.force_login(usuario)
        respuesta = self.client.get(URL_MOV, filtros)
        self.assertEqual(respuesta.status_code, 200)
        return [f["m"] for f in respuesta.context["filas"]], respuesta

    def test_cus23_almacenero_solo_ve_su_sede_aunque_pida_otra(self):
        filas, respuesta = self.movimientos(self.alm_tru, sede=self.chiclayo.pk)
        self.assertEqual({m.sede for m in filas}, {self.trujillo})
        self.assertEqual(len(filas), 2)
        self.assertNotIn("sede", respuesta.context["formulario"].fields)

    def test_cus23_administrador_ve_todas_y_filtra_por_sede_y_tipo(self):
        todas, _ = self.movimientos(self.admin)
        self.assertEqual(len(todas), 3)
        cix, _ = self.movimientos(self.admin, sede=self.chiclayo.pk)
        self.assertEqual({m.sede for m in cix}, {self.chiclayo})
        negativos, _ = self.movimientos(self.admin, tipo=T.AJUSTE_NEGATIVO)
        self.assertEqual([m.motivo for m in negativos], [M.MERMA])

    def test_cus23_filtro_de_fechas(self):
        hoy = timezone.localdate()
        filas, _ = self.movimientos(self.admin, desde=hoy.isoformat(), hasta=hoy.isoformat())
        self.assertEqual(len(filas), 3)
        filas, _ = self.movimientos(self.admin, desde=(hoy + timedelta(days=1)).isoformat())
        self.assertEqual(filas, [])
        _, respuesta = self.movimientos(self.admin, desde=hoy.isoformat(), hasta=(hoy - timedelta(days=1)).isoformat())
        self.assertTrue(respuesta.context["formulario"].errors.get("hasta"))

    def test_cus23_es_solo_lectura(self):
        _, respuesta = self.movimientos(self.admin)
        self.assertNotContains(respuesta, "Modificar")
        self.assertNotContains(respuesta, "Desactivar")
