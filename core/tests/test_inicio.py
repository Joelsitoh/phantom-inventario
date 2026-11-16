"""i_Principal: el inicio es un resumen del día por rol; los módulos están solo en el menú lateral."""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from compras import services as compras
from compras.models import Proveedor
from core.models import Rol
from core.tests.ayudantes import crear_categoria, crear_producto, crear_sede, crear_usuario
from inventario import services as inventario
from inventario.models import MotivoAjuste, TipoMovimiento as T
from ventas import services as ventas

URL = reverse("core:principal")


class InicioPorRolTest(TestCase):
    def setUp(self):
        self.trujillo, self.chiclayo = crear_sede("TRU", "Trujillo"), crear_sede("CIX", "Chiclayo")
        self.halo = crear_producto("7750000000031", crear_categoria(), nombre="Halo Infinite", stock_minimo=3,
                                   costo=Decimal("100.00"))
        self.admin = crear_usuario(Rol.ADMINISTRADOR)
        self.compras = crear_usuario(Rol.COMPRAS)
        self.vendedor = crear_usuario(Rol.VENDEDOR, self.trujillo, username="vrios")
        self.almacenero = crear_usuario(Rol.ALMACENERO, self.trujillo, username="lvega")
        inventario.registrar_ajuste(self.almacenero, self.halo, T.AJUSTE_POSITIVO, 5, MotivoAjuste.INVENTARIO_INICIAL)

    def datos(self, usuario):
        self.client.force_login(usuario)
        respuesta = self.client.get(URL)
        self.assertEqual(respuesta.status_code, 200)
        return respuesta, {d["etiqueta"]: d for d in respuesta.context["datos"]}

    def test_el_inicio_no_repite_los_modulos_del_menu(self):
        respuesta, _ = self.datos(self.admin)
        self.assertNotContains(respuesta, "Estos son los módulos")
        self.assertNotContains(respuesta, 'class="modulo"')
        self.assertContains(respuesta, "Así va toda la cadena hoy")

    def test_vendedor_ve_sus_ventas_de_hoy_y_su_accion_principal(self):
        borrador = ventas.borrador_vacio()
        ventas.agregar_al_borrador(borrador, self.halo, 2, self.trujillo)
        comprobante = ventas.registrar_venta(self.vendedor, {"tipo": "DNI", "numero": "72345678", "nombre": "Ana Torres"},
                                             borrador["items"])
        respuesta, datos = self.datos(self.vendedor)
        self.assertEqual(datos["Tus ventas de hoy"]["valor"], 1)
        self.assertEqual(datos["Tus ventas de hoy"]["detalle"], f"S/ {comprobante.total:,.2f}")
        self.assertEqual(respuesta.context["accion"]["url"], reverse("ventas:registrar_venta"))
        self.assertContains(respuesta, comprobante.numero)
        self.assertContains(respuesta, "Así va Trujillo hoy")

    def test_almacenero_ve_lo_que_tiene_pendiente_en_su_sede(self):
        proveedor = Proveedor.objects.create(ruc="20601111111", razon_social="Andina S.A.C.")
        compras.generar_orden(self.compras, proveedor, self.trujillo,
                              [{"producto_id": self.halo.pk, "cantidad": 4, "costo": "100.00"}])
        compras.generar_orden(self.compras, proveedor, self.chiclayo,                     # otra sede: no cuenta
                              [{"producto_id": self.halo.pk, "cantidad": 4, "costo": "100.00"}])
        _, datos = self.datos(self.almacenero)
        self.assertEqual(datos["Órdenes por recibir"]["valor"], 1)
        self.assertTrue(datos["Órdenes por recibir"]["atencion"])
        self.assertEqual(datos["Transferencias por recibir"]["valor"], 0)
        self.assertFalse(datos["Transferencias por recibir"]["atencion"])     # en cero no se resalta

    def test_compras_ve_solicitudes_pendientes_de_todas_las_sedes(self):
        compras.registrar_solicitud(self.almacenero, self.halo, 4)
        respuesta, datos = self.datos(self.compras)
        self.assertEqual(datos["Solicitudes pendientes"]["valor"], 1)
        self.assertEqual(respuesta.context["accion"]["url"], reverse("compras:orden_nueva"))

    def test_las_salidas_se_muestran_con_signo_menos(self):
        borrador = ventas.borrador_vacio()
        ventas.agregar_al_borrador(borrador, self.halo, 2, self.trujillo)
        ventas.registrar_venta(self.vendedor, {"tipo": "DNI", "numero": "72345678", "nombre": "Ana Torres"}, borrador["items"])
        respuesta, _ = self.datos(self.admin)
        filas = respuesta.context["recientes"]["filas"]
        self.assertEqual((filas[0]["valor"], filas[0]["positivo"]), ("−2", False))   # salida por venta
        self.assertEqual((filas[1]["valor"], filas[1]["positivo"]), ("+5", True))    # inventario inicial

    def test_cada_cifra_lleva_a_una_pantalla_que_el_rol_puede_abrir(self):
        for usuario in (self.admin, self.compras, self.vendedor, self.almacenero):
            _, datos = self.datos(usuario)
            for d in datos.values():
                if d["url"]:
                    with self.subTest(rol=usuario.rol, dato=d["etiqueta"]):
                        self.assertEqual(self.client.get(d["url"]).status_code, 200)
