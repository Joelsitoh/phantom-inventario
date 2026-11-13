"""E3 – CUS10 Consultar stock."""

from django.test import TestCase
from django.urls import reverse

from core.models import Rol
from core.tests.ayudantes import crear_categoria, crear_producto, crear_sede, crear_usuario
from inventario import services
from inventario.models import TipoMovimiento as T

URL = reverse("inventario:consultar_stock")


class Cus10ConsultarStockTest(TestCase):
    def setUp(self):
        self.trujillo = crear_sede("TRU", "Trujillo")
        self.chiclayo = crear_sede("CIX", "Chiclayo")
        self.juegos = crear_categoria("Videojuegos")
        self.consolas = crear_categoria("Consolas")
        self.kart = crear_producto("7750001", self.juegos, nombre="Mario Kart 8 Deluxe", stock_minimo=3)
        self.ps5 = crear_producto("7750002", self.consolas, nombre="PlayStation 5 Slim", stock_minimo=2)
        self.vendedor = crear_usuario(Rol.VENDEDOR, self.trujillo)
        self.admin = crear_usuario(Rol.ADMINISTRADOR)
        for producto, sede, cantidad in [(self.kart, self.trujillo, 10), (self.kart, self.chiclayo, 2),
                                         (self.ps5, self.trujillo, 1), (self.ps5, self.chiclayo, 6)]:
            services.actualizar_stock(producto, sede, cantidad, T.ENTRADA_COMPRA, self.admin, "NR-000001")

    def test_cus10_basico_muestra_stock_de_su_sede_y_las_demas(self):
        self.client.force_login(self.vendedor)
        respuesta = self.client.get(URL)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual([s.nombre for s in respuesta.context["sedes"]], ["Trujillo", "Chiclayo"])  # su sede primero
        self.assertContains(respuesta, "tu sede")
        fila_kart = next(f for f in respuesta.context["filas"] if f["producto"] == self.kart)
        self.assertEqual([c["stock"] for c in fila_kart["celdas"]], [10, 2])
        self.assertEqual(fila_kart["total"], 12)

    def test_cus10_marca_stock_minimo(self):
        self.client.force_login(self.vendedor)
        filas = {f["producto"]: f for f in self.client.get(URL).context["filas"]}
        self.assertEqual([c["en_minimo"] for c in filas[self.kart]["celdas"]], [False, True])   # 2 <= 3
        self.assertEqual([c["en_minimo"] for c in filas[self.ps5]["celdas"]], [True, False])    # 1 <= 2
        self.assertContains(self.client.get(URL), "stock-minimo")

    def test_cus10_busca_por_codigo_nombre_y_categoria(self):
        self.client.force_login(self.admin)
        def productos(**filtros):
            return [f["producto"] for f in self.client.get(URL, filtros).context["filas"]]
        self.assertEqual(productos(texto="7750002"), [self.ps5])
        self.assertEqual(productos(texto="kart"), [self.kart])
        self.assertEqual(productos(categoria=self.consolas.pk), [self.ps5])

    def test_cus10_administrador_ve_todas_las_sedes_sin_sede_propia(self):
        self.client.force_login(self.admin)
        respuesta = self.client.get(URL)
        self.assertIsNone(respuesta.context["sede_propia"])
        self.assertNotContains(respuesta, "tu sede")

    def test_cus10_sin_resultados(self):
        self.client.force_login(self.vendedor)
        self.assertContains(self.client.get(URL, {"texto": "zelda"}), "No se encontraron productos")

    def test_cus10_no_muestra_productos_inactivos(self):
        self.kart.activo = False
        self.kart.save()
        self.client.force_login(self.vendedor)
        self.assertNotContains(self.client.get(URL), "Mario Kart 8 Deluxe")
