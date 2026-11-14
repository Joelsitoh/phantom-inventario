"""E4 – CUS05 Registrar producto (flujo básico y alternos 3.1, 4.1, 4.2), CUS06, CUS07, CUS08 y CUS04."""

from django.test import TestCase
from django.urls import reverse

from catalogo.models import Categoria, Producto
from core.models import Rol
from core.tests.ayudantes import crear_categoria, crear_producto, crear_sede, crear_usuario
from inventario.models import MovimientoInventario, ProductoSede

URL_LISTA = reverse("catalogo:productos")
URL_NUEVO = reverse("catalogo:producto_nuevo")


def datos_producto(**cambios):
    datos = {"codigo": "7751234567890", "nombre": "Hollow Knight", "descripcion": "Metroidvania",
             "categoria": "", "plataforma": "NINTENDO_SWITCH", "marca": "Team Cherry",
             "precio_venta": "89.90", "costo": "55.00", "stock_minimo": "3"}
    datos.update(cambios)
    return datos


class Cus05RegistrarProductoTest(TestCase):
    def setUp(self):
        self.trujillo = crear_sede("TRU", "Trujillo")
        self.chiclayo = crear_sede("CIX", "Chiclayo")
        self.inactiva = crear_sede("LIM", "Lima")
        self.inactiva.activo = False
        self.inactiva.save()
        self.categoria = crear_categoria("Videojuegos")
        self.admin = crear_usuario(Rol.ADMINISTRADOR)
        self.client.force_login(self.admin)

    def test_cus05_basico_registra_activo_con_stock_0_en_cada_sede_activa(self):
        respuesta = self.client.post(URL_NUEVO, datos_producto(categoria=self.categoria.pk), follow=True)
        self.assertRedirects(respuesta, URL_LISTA)
        self.assertContains(respuesta, "Producto «7751234567890 – Hollow Knight» registrado correctamente.")
        producto = Producto.objects.get(codigo="7751234567890")
        self.assertTrue(producto.activo)
        filas = ProductoSede.objects.filter(producto=producto)
        self.assertEqual({f.sede for f in filas}, {self.trujillo, self.chiclayo})   # la sede inactiva no
        self.assertTrue(all(f.stock == 0 for f in filas))
        self.assertFalse(MovimientoInventario.objects.exists())  # el stock inicial se carga con un ajuste (CUS20)

    def test_cus05_fa31_cancelar_vuelve_al_listado_sin_guardar(self):
        pantalla = self.client.get(URL_NUEVO)
        self.assertContains(pantalla, f'href="{URL_LISTA}" class="btn btn-secundario">Cancelar')
        self.assertEqual(self.client.get(URL_LISTA).status_code, 200)
        self.assertFalse(Producto.objects.exists())

    def test_cus05_fa41_datos_no_validos_mensaje_junto_al_campo(self):
        casos = [
            ({"nombre": ""}, "nombre"),
            ({"precio_venta": "0"}, "precio_venta"),
            ({"costo": "-1"}, "costo"),
            ({"stock_minimo": "-2"}, "stock_minimo"),
            ({"stock_minimo": "1.5"}, "stock_minimo"),
            ({"plataforma": "SEGA"}, "plataforma"),
            ({"categoria": ""}, "categoria"),
            ({"precio_venta": "50.00", "costo": "55.00"}, "precio_venta"),   # precio menor que el costo
        ]
        for cambio, campo in casos:
            with self.subTest(campo=campo, cambio=cambio):
                datos = datos_producto(categoria=self.categoria.pk)
                datos.update(cambio)
                respuesta = self.client.post(URL_NUEVO, datos)
                self.assertEqual(respuesta.status_code, 200)
                self.assertTrue(respuesta.context["formulario"].errors.get(campo), campo)
        self.assertFalse(Producto.objects.exists())

    def test_cus05_fa41_categoria_inactiva(self):
        inactiva = Categoria.objects.create(nombre="Retro", activo=False)
        respuesta = self.client.post(URL_NUEVO, datos_producto(categoria=inactiva.pk))
        self.assertTrue(respuesta.context["formulario"].errors.get("categoria"))
        self.assertFalse(Producto.objects.exists())

    def test_cus05_fa42_codigo_duplicado(self):
        crear_producto("7751234567890", self.categoria)
        respuesta = self.client.post(URL_NUEVO, datos_producto(categoria=self.categoria.pk, nombre="Otro"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context["formulario"].errors["codigo"], ["El código ya está registrado."])
        self.assertEqual(Producto.objects.count(), 1)

    def test_cus05_solo_el_administrador_registra(self):
        self.client.force_login(crear_usuario(Rol.VENDEDOR, self.trujillo))
        respuesta = self.client.post(URL_NUEVO, datos_producto(categoria=self.categoria.pk))
        self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(Producto.objects.exists())


class Cus06a08ProductosTest(TestCase):
    def setUp(self):
        self.categoria = crear_categoria("Consolas")
        self.producto = crear_producto("7750000000086", self.categoria, nombre="PlayStation 5 Slim")
        self.otro = crear_producto("7750000000093", self.categoria, nombre="Xbox Series S", marca="Microsoft")
        self.client.force_login(crear_usuario(Rol.ADMINISTRADOR))

    def test_cus06_lista_y_busca(self):
        respuesta = self.client.get(URL_LISTA, {"q": "xbox"})
        self.assertContains(respuesta, "Xbox Series S")
        self.assertNotContains(respuesta, "PlayStation 5 Slim")
        self.assertContains(self.client.get(URL_LISTA, {"q": "Microsoft"}), "Xbox Series S")

    def test_cus07_modificar_no_cambia_el_codigo(self):
        url = reverse("catalogo:producto_modificar", args=[self.producto.pk])
        datos = datos_producto(codigo="9999999999999", nombre="PS5 Slim 1 TB", categoria=self.categoria.pk,
                               precio_venta="2399.00")
        self.assertRedirects(self.client.post(url, datos), URL_LISTA)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.codigo, "7750000000086")
        self.assertEqual(self.producto.nombre, "PS5 Slim 1 TB")
        self.assertEqual(str(self.producto.precio_venta), "2399.00")

    def test_cus08_desactivar_y_activar_solo_por_post(self):
        url = reverse("catalogo:producto_estado", args=[self.producto.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        respuesta = self.client.post(url, follow=True)
        self.assertContains(respuesta, "desactivado")
        self.producto.refresh_from_db()
        self.assertFalse(self.producto.activo)
        self.assertTrue(Producto.objects.filter(pk=self.producto.pk).exists())  # nunca se elimina
        self.client.post(url)
        self.producto.refresh_from_db()
        self.assertTrue(self.producto.activo)

    def test_cus08_filtrar_inactivos(self):
        self.client.post(reverse("catalogo:producto_estado", args=[self.otro.pk]))
        respuesta = self.client.get(URL_LISTA, {"estado": "inactivos"})
        self.assertContains(respuesta, "Xbox Series S")
        self.assertNotContains(respuesta, "PlayStation 5 Slim")


class Cus04CategoriasTest(TestCase):
    def setUp(self):
        self.client.force_login(crear_usuario(Rol.ADMINISTRADOR))

    def test_cus04_registrar_y_nombre_repetido_sin_importar_mayusculas(self):
        url = reverse("catalogo:categoria_nueva")
        self.assertRedirects(self.client.post(url, {"nombre": "Retro", "descripcion": ""}), reverse("catalogo:categorias"))
        respuesta = self.client.post(url, {"nombre": "retro", "descripcion": ""})
        self.assertEqual(respuesta.context["formulario"].errors["nombre"], ["Ya existe una categoría con ese nombre."])
        self.assertEqual(Categoria.objects.count(), 1)

    def test_cus04_desactivada_no_se_ofrece_para_productos_nuevos(self):
        categoria = crear_categoria("Retro")
        self.client.post(reverse("catalogo:categoria_estado", args=[categoria.pk]))
        formulario = self.client.get(URL_NUEVO).context["formulario"]
        self.assertNotIn(categoria, formulario.fields["categoria"].queryset)
