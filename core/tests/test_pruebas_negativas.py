"""Pruebas NEGATIVAS (Negative Testing) y de seguridad básica.

Se mete a propósito lo que NO se debe aceptar: datos vacíos, letras donde van números,
direcciones inventadas, textos con código, acceso a datos de otra sede. El sistema debe
responder con un mensaje o un 403/404, nunca con un error del servidor (500), y sin guardar nada.
"""

from django.test import Client, TestCase
from django.urls import reverse

from catalogo.models import Categoria
from core.models import Rol
from core.tests.ayudantes import CLAVE_PRUEBA, crear_categoria, crear_producto, crear_sede, crear_usuario
from inventario import services as inventario
from inventario.models import MotivoAjuste, MovimientoInventario, TipoMovimiento as T
from ventas.models import ComprobanteVenta

URL_LOGIN = reverse("core:iniciar_sesion")


class InicioDeSesionNegativoTest(TestCase):
    def setUp(self):
        crear_usuario(Rol.VENDEDOR, crear_sede(), username="vrios")

    def entra(self, usuario, clave):
        respuesta = self.client.post(URL_LOGIN, {"username": usuario, "password": clave})
        entro = "_auth_user_id" in self.client.session
        self.client.logout()
        return respuesta, entro

    def test_contrasena_con_espacio_al_final_o_al_inicio_no_entra(self):
        for clave in (CLAVE_PRUEBA + " ", " " + CLAVE_PRUEBA, CLAVE_PRUEBA.lower()):
            with self.subTest(clave=repr(clave)):
                respuesta, entro = self.entra("vrios", clave)
                self.assertFalse(entro)
                self.assertContains(respuesta, "Usuario o contraseña incorrectos")

    def test_usuario_con_espacio_en_medio_no_entra(self):
        self.assertFalse(self.entra("v rios", CLAVE_PRUEBA)[1])

    def test_espacios_alrededor_del_usuario_se_ignoran(self):
        # Como en el correo o el banco: «  vrios » es el mismo usuario. La contraseña no se recorta.
        self.assertTrue(self.entra("  vrios ", CLAVE_PRUEBA)[1])

    def test_campos_vacios(self):
        for usuario, clave in (("", ""), ("vrios", ""), ("", CLAVE_PRUEBA), ("   ", "   ")):
            with self.subTest(usuario=usuario, clave=clave):
                respuesta, entro = self.entra(usuario, clave)
                self.assertFalse(entro)
                self.assertEqual(respuesta.status_code, 200)

    def test_inyeccion_sql_en_el_login_no_entra(self):
        self.assertFalse(self.entra("' OR '1'='1", "' OR '1'='1")[1])
        self.assertFalse(self.entra("vrios'--", "x")[1])


class DatosMalFormadosTest(TestCase):
    def setUp(self):
        self.sede = crear_sede()
        self.vendedor = crear_usuario(Rol.VENDEDOR, self.sede)
        self.almacenero = crear_usuario(Rol.ALMACENERO, self.sede)
        self.producto = crear_producto("7750000000062", crear_categoria(), nombre="Mario Kart 8 Deluxe")
        inventario.registrar_ajuste(self.almacenero, self.producto, T.AJUSTE_POSITIVO, 5, MotivoAjuste.INVENTARIO_INICIAL)

    def test_letras_decimales_y_negativos_en_cantidades(self):
        self.client.force_login(self.vendedor)
        for cantidad in ("abc", "1.5", "-3", "", "1e3", " "):
            with self.subTest(cantidad=cantidad):
                respuesta = self.client.post(reverse("ventas:venta_agregar"), {"texto": "Mario", "cantidad": cantidad})
                self.assertEqual(respuesta.status_code, 200)
                self.assertTrue(respuesta.context["form_producto"].errors)
        self.assertFalse(self.client.session.get("venta_borrador", {}).get("items"))

    def test_costo_que_no_es_numero_en_la_orden(self):
        from compras.models import Proveedor
        proveedor = Proveedor.objects.create(ruc="20601111111", razon_social="Andina S.A.C.", direccion="Lima")
        self.client.force_login(crear_usuario(Rol.COMPRAS))
        self.client.post(reverse("compras:orden_elegir"), {"proveedor": proveedor.pk, "sede": self.sede.pk})
        self.client.post(reverse("compras:orden_agregar_producto"), {"texto": "Mario", "cantidad": "2", "costo": ""})
        for costo in ("nan", "infinity", "abc", "-5", "100000"):
            with self.subTest(costo=costo):
                respuesta = self.client.post(reverse("compras:orden_generar"),
                                             {f"cantidad_{self.producto.pk}": "2", f"costo_{self.producto.pk}": costo},
                                             follow=True)
                self.assertEqual(respuesta.status_code, 200)
        from compras.models import OrdenCompra
        self.assertFalse(OrdenCompra.objects.exists())

    def test_direcciones_inventadas_dan_404_no_500(self):
        compras = crear_usuario(Rol.COMPRAS)
        admin = crear_usuario(Rol.ADMINISTRADOR)
        for usuario, url in ((admin, "/catalogo/productos/999999/modificar/"), (compras, "/compras/ordenes/99999999999999999999/"),
                             (self.almacenero, "/inventario/transferencias/0/"), (admin, "/no-existe/")):
            with self.subTest(url=url):
                self.client.force_login(usuario)          # cada uno con el rol que sí entra a esa pantalla
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_parametros_manipulados_en_la_url(self):
        self.client.force_login(self.almacenero)
        for valor in ("abc", "-1", "99999999999999999999", "1 OR 1=1"):
            with self.subTest(valor=valor):
                self.assertEqual(self.client.get(reverse("inventario:ajuste"), {"producto": valor}).status_code, 200)

    def test_solo_post_en_las_acciones_que_cambian_datos(self):
        self.client.force_login(self.vendedor)
        for url in (reverse("ventas:venta_confirmar"), reverse("ventas:venta_cancelar"), reverse("ventas:venta_agregar")):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 405)

    def test_formulario_sin_token_csrf_se_rechaza(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.vendedor)
        respuesta = cliente.post(reverse("ventas:venta_agregar"), {"texto": "Mario", "cantidad": "1"})
        self.assertEqual(respuesta.status_code, 403)


class TextosConCodigoTest(TestCase):
    """Un nombre con etiquetas HTML se muestra como texto; no se ejecuta en el navegador (XSS)."""

    def test_nombre_con_script_se_muestra_escapado(self):
        self.client.force_login(crear_usuario(Rol.ADMINISTRADOR))
        Categoria.objects.create(nombre='<script>alert("x")</script>')
        respuesta = self.client.get(reverse("catalogo:categorias"))
        self.assertNotContains(respuesta, '<script>alert("x")</script>')
        self.assertContains(respuesta, "&lt;script&gt;")

    def test_busqueda_con_comodines_y_comillas_no_falla(self):
        self.client.force_login(crear_usuario(Rol.ADMINISTRADOR))
        for texto in ("%", "_", "'", '"', "\\", "' OR 1=1 --", "😀"):
            with self.subTest(texto=texto):
                self.assertEqual(self.client.get(reverse("catalogo:productos"), {"q": texto}).status_code, 200)


class AccesoIndebidoTest(TestCase):
    """RN14 desde el lado negativo: nadie toca datos de otra sede ni pantallas de otro rol."""

    def setUp(self):
        self.trujillo, self.chiclayo = crear_sede("TRU", "Trujillo"), crear_sede("CIX", "Chiclayo")
        self.producto = crear_producto("7750000000062", crear_categoria())
        self.alm_tru = crear_usuario(Rol.ALMACENERO, self.trujillo, username="lvega")
        self.alm_cix = crear_usuario(Rol.ALMACENERO, self.chiclayo, username="jquispe")
        inventario.registrar_ajuste(self.alm_tru, self.producto, T.AJUSTE_POSITIVO, 5, MotivoAjuste.INVENTARIO_INICIAL)

    def test_la_sede_enviada_por_el_formulario_se_ignora(self):
        self.client.force_login(self.alm_cix)
        self.client.post(reverse("inventario:ajuste"), {"producto": self.producto.pk, "tipo": T.AJUSTE_POSITIVO,
                                                        "cantidad": 2, "motivo": MotivoAjuste.DIFERENCIA_CONTEO,
                                                        "sede": self.trujillo.pk})
        self.assertEqual(inventario.stock_en_sede(self.producto, self.trujillo), 5)     # Trujillo no cambia
        self.assertEqual(inventario.stock_en_sede(self.producto, self.chiclayo), 2)     # solo su sede

    def test_vendedor_no_ve_comprobantes_de_otra_sede_cambiando_el_numero(self):
        vendedor_tru = crear_usuario(Rol.VENDEDOR, self.trujillo, username="vrios")
        from ventas import services as ventas
        borrador = ventas.borrador_vacio()
        ventas.agregar_al_borrador(borrador, self.producto, 1, self.trujillo)
        comprobante = ventas.registrar_venta(vendedor_tru, {"tipo": "DNI", "numero": "72345678", "nombre": "Ana"},
                                             borrador["items"])
        self.client.force_login(crear_usuario(Rol.VENDEDOR, self.chiclayo, username="mchavez"))
        self.assertEqual(self.client.get(reverse("ventas:comprobante", args=[comprobante.pk])).status_code, 404)
        self.assertEqual(ComprobanteVenta.objects.count(), 1)

    def test_cada_rol_no_entra_a_pantallas_de_otro_rol(self):
        casos = [(self.alm_tru, reverse("ventas:registrar_venta")), (self.alm_tru, reverse("core:usuarios")),
                 (crear_usuario(Rol.VENDEDOR, self.trujillo, username="vrios"), reverse("inventario:ajuste")),
                 (crear_usuario(Rol.COMPRAS), reverse("reportes:reportes"))]
        for usuario, url in casos:
            with self.subTest(usuario=usuario.username, url=url):
                self.client.force_login(usuario)
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_movimientos_nunca_se_borran_desde_la_web(self):
        cantidad = MovimientoInventario.objects.count()
        self.client.force_login(crear_usuario(Rol.ADMINISTRADOR))
        self.client.post(reverse("inventario:movimientos"), {"borrar": "1"})
        self.assertEqual(MovimientoInventario.objects.count(), cantidad)
