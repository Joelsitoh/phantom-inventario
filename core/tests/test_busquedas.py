"""Pruebas FUNCIONALES (caja negra) de búsquedas y filtros.

Regla para todos los buscadores: encuentran por PARTE del texto, sin importar mayúsculas,
tildes ni espacios al inicio o al final. El código de barras, en cambio, se busca completo en
la venta, el ajuste y la transferencia (como lo lee el escáner), para no traer productos equivocados.
"""

from django.test import TestCase
from django.urls import reverse

from core.models import Rol
from core.tests.ayudantes import crear_categoria, crear_producto, crear_sede, crear_usuario
from inventario import services as inventario
from inventario.models import MotivoAjuste, TipoMovimiento as T


class BuscadoresTest(TestCase):
    def setUp(self):
        self.sede = crear_sede()
        accesorios = crear_categoria("Accesorios")
        self.joycon = crear_producto("7750000000130", accesorios, nombre="Joy-Con par Neón", marca="Nintendo")
        self.audifonos = crear_producto("7750000000147", accesorios, nombre="Audífonos HyperX Cloud II", marca="HyperX")
        self.kart = crear_producto("7750000000062", crear_categoria("Videojuegos"), nombre="Mario Kart 8 Deluxe",
                                   marca="Nintendo")
        self.admin = crear_usuario(Rol.ADMINISTRADOR)
        self.client.force_login(self.admin)

    def nombres(self, respuesta):
        return {fila["objeto"].nombre for fila in respuesta.context["filas"]}

    def test_busca_por_parte_del_nombre_sin_mayusculas(self):
        respuesta = self.client.get(reverse("catalogo:productos"), {"q": "kart"})
        self.assertEqual(self.nombres(respuesta), {"Mario Kart 8 Deluxe"})
        self.assertEqual(self.nombres(self.client.get(reverse("catalogo:productos"), {"q": "MARIO KART"})),
                         {"Mario Kart 8 Deluxe"})

    def test_busca_sin_importar_tildes(self):
        self.assertEqual(self.nombres(self.client.get(reverse("catalogo:productos"), {"q": "neon"})), {"Joy-Con par Neón"})
        self.assertEqual(self.nombres(self.client.get(reverse("catalogo:productos"), {"q": "audifonos"})),
                         {"Audífonos HyperX Cloud II"})
        self.assertEqual(self.nombres(self.client.get(reverse("catalogo:productos"), {"q": "NEÓN"})), {"Joy-Con par Neón"})

    def test_espacios_alrededor_se_ignoran(self):
        self.assertEqual(self.nombres(self.client.get(reverse("catalogo:productos"), {"q": "   kart  "})),
                         {"Mario Kart 8 Deluxe"})

    def test_busca_por_marca_categoria_y_parte_del_codigo(self):
        self.assertEqual(self.nombres(self.client.get(reverse("catalogo:productos"), {"q": "nintendo"})),
                         {"Joy-Con par Neón", "Mario Kart 8 Deluxe"})
        self.assertEqual(self.nombres(self.client.get(reverse("catalogo:productos"), {"q": "accesorios"})),
                         {"Joy-Con par Neón", "Audífonos HyperX Cloud II"})
        self.assertEqual(self.nombres(self.client.get(reverse("catalogo:productos"), {"q": "0062"})),
                         {"Mario Kart 8 Deluxe"})

    def test_sin_resultados_muestra_aviso_y_no_falla(self):
        respuesta = self.client.get(reverse("catalogo:productos"), {"q": "zelda"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(self.nombres(respuesta), set())

    def test_busqueda_vacia_muestra_todo(self):
        self.assertEqual(len(self.nombres(self.client.get(reverse("catalogo:productos"), {"q": ""}))), 3)

    def test_usuarios_por_nombre_sin_tildes_y_por_dni(self):
        crear_usuario(Rol.VENDEDOR, self.sede, username="vrios", first_name="Valeria", dni="70000011")
        respuesta = self.client.get(reverse("core:usuarios"), {"q": "valeria"})
        self.assertEqual({f["objeto"].username for f in respuesta.context["filas"]}, {"vrios"})
        respuesta = self.client.get(reverse("core:usuarios"), {"q": "70000011"})
        self.assertEqual({f["objeto"].username for f in respuesta.context["filas"]}, {"vrios"})

    def test_filtro_de_estado_y_texto_juntos(self):
        self.client.post(reverse("catalogo:producto_estado", args=[self.joycon.pk]))   # desactiva
        respuesta = self.client.get(reverse("catalogo:productos"), {"q": "nintendo", "estado": "activos"})
        self.assertEqual(self.nombres(respuesta), {"Mario Kart 8 Deluxe"})
        respuesta = self.client.get(reverse("catalogo:productos"), {"q": "nintendo", "estado": "inactivos"})
        self.assertEqual(self.nombres(respuesta), {"Joy-Con par Neón"})


class BuscarProductoEnOperacionesTest(TestCase):
    """Venta, ajuste y transferencia: el código va completo; el nombre, por partes y sin tildes."""

    def setUp(self):
        self.sede = crear_sede()
        categoria = crear_categoria()
        self.joycon = crear_producto("7750000000130", categoria, nombre="Joy-Con par Neón")
        self.kart = crear_producto("7750000000062", categoria, nombre="Mario Kart 8 Deluxe")

    def test_codigo_completo_si_parcial_no(self):
        self.assertEqual(list(inventario.buscar_producto("7750000000062")), [self.kart])
        self.assertEqual(list(inventario.buscar_producto("775000000006")), [])   # el escáner lee el código entero

    def test_nombre_parcial_sin_tildes_y_con_espacios(self):
        self.assertEqual(list(inventario.buscar_producto("  neon ")), [self.joycon])

    def test_varias_coincidencias_y_producto_inactivo(self):
        self.assertEqual(set(inventario.buscar_producto("a")), {self.joycon, self.kart})
        self.kart.activo = False
        self.kart.save()
        self.assertEqual(list(inventario.buscar_producto("kart")), [])


class FiltrosDeMovimientosYStockTest(TestCase):
    def setUp(self):
        self.trujillo, self.chiclayo = crear_sede("TRU", "Trujillo"), crear_sede("CIX", "Chiclayo")
        self.producto = crear_producto("7750000000130", crear_categoria(), nombre="Joy-Con par Neón")
        alm = crear_usuario(Rol.ALMACENERO, self.trujillo)
        inventario.registrar_ajuste(alm, self.producto, T.AJUSTE_POSITIVO, 5, MotivoAjuste.INVENTARIO_INICIAL)
        self.client.force_login(crear_usuario(Rol.ADMINISTRADOR))

    def test_movimientos_por_nombre_sin_tildes_documento_y_tipo(self):
        url = reverse("inventario:movimientos")
        self.assertEqual(self.client.get(url, {"texto": "neon"}).context["pagina"].paginator.count, 1)
        self.assertEqual(self.client.get(url, {"texto": "ajuste"}).context["pagina"].paginator.count, 1)
        self.assertEqual(self.client.get(url, {"tipo": T.SALIDA_VENTA}).context["pagina"].paginator.count, 0)
        self.assertEqual(self.client.get(url, {"sede": self.chiclayo.pk}).context["pagina"].paginator.count, 0)

    def test_consultar_stock_sin_tildes(self):
        respuesta = self.client.get(reverse("inventario:consultar_stock"), {"texto": "NEON"})
        self.assertContains(respuesta, "Joy-Con par Neón")
