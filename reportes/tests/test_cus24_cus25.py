"""E10 – CUS24 Generar reporte de inventario (básico, 4.1, 4.2) y CUS25 Exportar reporte."""

from decimal import Decimal
from io import BytesIO

from django.test import TestCase
from django.urls import reverse

from core.models import Rol
from core.tests.ayudantes import crear_categoria, crear_producto, crear_sede, crear_usuario
from inventario import services as inventario
from inventario.models import MotivoAjuste, TipoMovimiento as T

URL = reverse("reportes:reportes")
URL_EXPORTAR = reverse("reportes:exportar")


class Cus24ReporteTest(TestCase):
    def setUp(self):
        self.trujillo = crear_sede("TRU", "Trujillo")
        self.chiclayo = crear_sede("CIX", "Chiclayo")
        categoria = crear_categoria("Consolas")
        self.ps5 = crear_producto("7750000000086", categoria, nombre="PlayStation 5 Slim", stock_minimo=2,
                                  costo=Decimal("2050.00"))
        self.xbox = crear_producto("7750000000093", categoria, nombre="Xbox Series S", stock_minimo=2,
                                   costo=Decimal("1200.00"))
        for producto in (self.ps5, self.xbox):
            inventario.asegurar_existencias_de_producto(producto)
        for sede, producto, cantidad in ((self.trujillo, self.ps5, 1), (self.trujillo, self.xbox, 4),
                                         (self.chiclayo, self.ps5, 4), (self.chiclayo, self.xbox, 3)):
            inventario.registrar_ajuste(crear_usuario(Rol.ALMACENERO, sede, username=f"a{sede.codigo}{producto.pk}"),
                                        producto, T.AJUSTE_POSITIVO, cantidad, MotivoAjuste.INVENTARIO_INICIAL)
        self.client.force_login(crear_usuario(Rol.ADMINISTRADOR))

    def reporte(self, tipo, sede=None):
        respuesta = self.client.get(URL, {"tipo": tipo, "sede": sede.pk if sede else ""})
        self.assertEqual(respuesta.status_code, 200)
        return respuesta.context["reporte"], respuesta

    def test_cus24_basico_stock_actual_todas_las_sedes(self):
        reporte, respuesta = self.reporte("STOCK")
        self.assertEqual(reporte["productos"], 4)                       # una fila por producto y sede
        self.assertEqual(reporte["totales"]["stock"], 12)
        self.assertContains(respuesta, "Exportar PDF")
        un_sede, _ = self.reporte("STOCK", self.trujillo)
        self.assertEqual({f["sede"] for f in un_sede["filas"]}, {"Trujillo"})
        self.assertEqual(un_sede["totales"]["stock"], 5)

    def test_cus24_stock_minimo_con_faltante(self):
        reporte, _ = self.reporte("MINIMO")
        self.assertEqual([(f["producto"], f["sede"], f["faltante"]) for f in reporte["filas"]],
                         [("PlayStation 5 Slim", "Trujillo", 1)])           # 1 ≤ 2; los demás están por encima
        self.assertEqual(reporte["totales"]["faltante"], 1)

    def test_cus24_inventario_valorizado(self):
        reporte, respuesta = self.reporte("VALORIZADO", self.trujillo)
        self.assertEqual(reporte["totales"]["valor"], Decimal("6850.00"))   # 1 × 2050 + 4 × 1200
        self.assertContains(respuesta, "S/ 6,850.00")

    def test_cus24_fa41_no_existe_informacion(self):
        reporte, respuesta = self.reporte("MINIMO", self.chiclayo)
        self.assertTrue(reporte["vacio"])
        self.assertContains(respuesta, "No existe información para este reporte")
        self.assertNotContains(respuesta, "Exportar PDF")

    def test_cus24_tipo_no_valido(self):
        respuesta = self.client.get(URL, {"tipo": "OTRO"})
        self.assertIsNone(respuesta.context["reporte"])
        self.assertTrue(respuesta.context["formulario"].errors.get("tipo"))

    def test_cus24_fa42_cus25_exportar_pdf_y_excel(self):
        from openpyxl import load_workbook

        pdf = self.client.get(URL_EXPORTAR, {"tipo": "VALORIZADO", "sede": self.trujillo.pk, "formato": "pdf"})
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        excel = self.client.get(URL_EXPORTAR, {"tipo": "VALORIZADO", "sede": self.trujillo.pk, "formato": "excel"})
        self.assertIn(".xlsx", excel["Content-Disposition"])
        hoja = load_workbook(BytesIO(excel.content)).active
        self.assertEqual(hoja["A1"].value, "PHANTOM: Inventario valorizado")
        self.assertEqual([c.value for c in hoja[5]][:5], ["Código", "Producto", "Categoría", "Sede", "Stock"])
        # Excel calcula solo: valor = stock × costo y los totales con SUMA (Python no calcula fórmulas).
        self.assertEqual(hoja["G6"].value, "=E6*F6")
        self.assertEqual(hoja["E8"].value, "=SUM(E6:E7)")
        self.assertEqual(hoja["G8"].value, "=SUM(G6:G7)")
        self.assertEqual(hoja.freeze_panes, "A6")
        minimo = load_workbook(BytesIO(self.client.get(URL_EXPORTAR, {"tipo": "MINIMO", "formato": "excel"}).content)).active
        self.assertEqual(minimo["G6"].value, "=F6-E6")                      # faltante = mínimo − stock
        self.assertEqual(minimo["G7"].value, "=SUM(G6:G6)")

    def test_cus25_no_exporta_si_no_hay_informacion(self):
        respuesta = self.client.get(URL_EXPORTAR, {"tipo": "MINIMO", "sede": self.chiclayo.pk, "formato": "pdf"}, follow=True)
        self.assertContains(respuesta, "No existe información para exportar.")

    def test_cus24_solo_administrador(self):
        self.client.force_login(crear_usuario(Rol.COMPRAS, username="cmp"))
        self.assertEqual(self.client.get(URL_EXPORTAR, {"tipo": "STOCK", "formato": "pdf"}).status_code, 403)
