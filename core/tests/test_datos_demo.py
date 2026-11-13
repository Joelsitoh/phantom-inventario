"""El comando cargar_datos_demo se puede ejecutar varias veces sin duplicar (PLAN_SISTEMA sección 9)."""

from io import StringIO

from django.contrib.auth import authenticate
from django.core.management import call_command
from django.test import TestCase

from core.management.commands.cargar_datos_demo import CLAVE_DEMO, USUARIOS
from core.models import Rol, Sede, Usuario


class DatosDemoTest(TestCase):
    def test_carga_dos_veces_sin_duplicar(self):
        call_command("cargar_datos_demo", stdout=StringIO())
        call_command("cargar_datos_demo", stdout=StringIO())
        self.assertEqual(Sede.objects.count(), 3)
        self.assertEqual(Usuario.objects.count(), len(USUARIOS))
        self.assertEqual(set(Usuario.objects.values_list("rol", flat=True)), set(Rol.values))

    def test_usuarios_demo_pueden_entrar(self):
        call_command("cargar_datos_demo", stdout=StringIO())
        for username, *_ in USUARIOS:
            with self.subTest(usuario=username):
                self.assertIsNotNone(authenticate(username=username, password=CLAVE_DEMO))


class DatosDemoInventarioTest(TestCase):
    def test_productos_y_stock_inicial_sin_duplicar(self):
        from catalogo.models import Producto
        from core.management.commands.cargar_datos_demo import PRODUCTOS
        from inventario.models import MovimientoInventario, ProductoSede

        call_command("cargar_datos_demo", stdout=StringIO())
        movimientos = MovimientoInventario.objects.count()
        call_command("cargar_datos_demo", stdout=StringIO())
        self.assertEqual(Producto.objects.count(), len(PRODUCTOS))
        self.assertEqual(ProductoSede.objects.count(), len(PRODUCTOS) * 3)  # stock 0 o más en cada sede
        self.assertEqual(MovimientoInventario.objects.count(), movimientos)  # la 2.a vez no repite el inventario inicial
        self.assertTrue(all(m.motivo == "INVENTARIO_INICIAL" for m in MovimientoInventario.objects.all()))
        # Hay productos en stock mínimo para poder demostrar alertas (PLAN 9).
        en_minimo = [f for f in ProductoSede.objects.select_related("producto") if f.stock <= f.producto.stock_minimo]
        self.assertGreaterEqual(len(en_minimo), 3)


class DatosDemoCompletosTest(TestCase):
    def test_proveedores_clientes_y_solicitudes_sin_duplicar(self):
        from compras.models import Proveedor, SolicitudReposicion
        from ventas.models import Cliente

        call_command("cargar_datos_demo", stdout=StringIO())
        call_command("cargar_datos_demo", stdout=StringIO())
        self.assertEqual(Proveedor.objects.count(), 3)
        self.assertEqual(Cliente.objects.count(), 5)
        solicitudes = list(SolicitudReposicion.objects.all())
        self.assertEqual(len(solicitudes), 2)
        self.assertTrue(all(s.estado == "PENDIENTE" and s.numero.startswith("SR-") for s in solicitudes))
