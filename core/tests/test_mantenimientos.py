"""E4 – CUS02 Usuarios, CUS03 Sedes y CUS09 Proveedores."""

from django.test import TestCase
from django.urls import reverse

from compras.models import Proveedor
from core.models import Rol, Sede, Usuario
from inventario.models import ProductoSede

from .ayudantes import CLAVE_PRUEBA, crear_producto, crear_sede, crear_usuario


def datos_usuario(**cambios):
    datos = {"username": "nuevo.vendedor", "first_name": "Rosa", "last_name": "Paredes Luna", "dni": "45678912",
             "email": "", "rol": Rol.VENDEDOR, "sede": "", "contrasena": "Tienda.Phantom.2026",
             "confirmacion": "Tienda.Phantom.2026"}
    datos.update(cambios)
    return datos


class Cus02UsuariosTest(TestCase):
    def setUp(self):
        self.sede = crear_sede()
        self.admin = crear_usuario(Rol.ADMINISTRADOR)
        self.client.force_login(self.admin)
        self.url = reverse("core:usuario_nuevo")

    def test_cus02_registrar_con_contrasena_inicial_cifrada(self):
        respuesta = self.client.post(self.url, datos_usuario(sede=self.sede.pk))
        self.assertRedirects(respuesta, reverse("core:usuarios"))
        nuevo = Usuario.objects.get(username="nuevo.vendedor")
        self.assertTrue(nuevo.password.startswith("pbkdf2_sha256$"))   # RNF01
        self.assertEqual(nuevo.sede, self.sede)
        self.client.logout()
        login = self.client.post(reverse("core:iniciar_sesion"),
                                 {"username": "nuevo.vendedor", "password": "Tienda.Phantom.2026"})
        self.assertRedirects(login, reverse("core:principal"))

    def test_cus02_vendedor_sin_sede_rechazado(self):
        respuesta = self.client.post(self.url, datos_usuario())
        self.assertEqual(respuesta.context["formulario"].errors["sede"],
                         ["La sede es obligatoria para Vendedor y Almacenero."])

    def test_cus02_administrador_no_lleva_sede(self):
        # Si se elige una sede para un Administrador, se avisa y no se guarda (no se descarta en silencio).
        respuesta = self.client.post(self.url, datos_usuario(username="otro.admin", rol=Rol.ADMINISTRADOR,
                                                             sede=self.sede.pk))
        self.assertIn("no lleva sede", respuesta.context["formulario"].errors["sede"][0])
        self.assertFalse(Usuario.objects.filter(username="otro.admin").exists())
        self.client.post(self.url, datos_usuario(username="otro.admin", rol=Rol.ADMINISTRADOR, sede=""))
        self.assertIsNone(Usuario.objects.get(username="otro.admin").sede)

    def test_cus02_guardar_sin_cambios_no_dice_modificado(self):
        vendedor = crear_usuario(Rol.VENDEDOR, self.sede)
        url = reverse("core:usuario_modificar", args=[vendedor.pk])
        datos = {campo.name: campo.value() or "" for campo in self.client.get(url).context["formulario"]
                 if not campo.field.disabled}
        respuesta = self.client.post(url, datos, follow=True)
        self.assertContains(respuesta, "No se hizo ningún cambio en el usuario")
        self.assertNotContains(respuesta, "modificado correctamente")

    def test_cus02_datos_repetidos_y_contrasenas(self):
        casos = [
            ({"username": self.admin.username.upper()}, "username"),
            ({"username": "rosa paredes"}, "username"),      # con espacio
            ({"username": "rpáredes"}, "username"),          # con tilde
            ({"username": "rp"}, "username"),                # muy corto (mínimo 3)
            ({"username": "r" * 31}, "username"),            # muy largo (máximo 30)
            ({"dni": self.admin.dni}, "dni"),
            ({"dni": "123"}, "dni"),
            ({"confirmacion": "otra"}, "confirmacion"),
            ({"contrasena": "123", "confirmacion": "123"}, "contrasena"),
        ]
        for cambio, campo in casos:
            with self.subTest(campo=campo):
                respuesta = self.client.post(self.url, datos_usuario(sede=self.sede.pk, **cambio))
                self.assertTrue(respuesta.context["formulario"].errors.get(campo))
        self.assertFalse(Usuario.objects.filter(first_name="Rosa").exists())

    def test_cus02_no_puede_desactivarse_ni_quitarse_el_rol_a_si_mismo(self):
        respuesta = self.client.post(reverse("core:usuario_estado", args=[self.admin.pk]), follow=True)
        self.assertContains(respuesta, "No puede desactivar su propio usuario.")
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        datos = datos_usuario(first_name="A", last_name="B", dni=self.admin.dni, rol=Rol.COMPRAS,
                              contrasena="", confirmacion="")
        respuesta = self.client.post(reverse("core:usuario_modificar", args=[self.admin.pk]), datos)
        self.assertTrue(respuesta.context["formulario"].errors.get("rol"))

    def test_cus02_desactivado_no_inicia_sesion(self):
        vendedor = crear_usuario(Rol.VENDEDOR, self.sede)
        self.client.post(reverse("core:usuario_estado", args=[vendedor.pk]))
        self.client.logout()
        respuesta = self.client.post(reverse("core:iniciar_sesion"), {"username": vendedor.username, "password": CLAVE_PRUEBA})
        self.assertContains(respuesta, "Usuario o contraseña incorrectos")

    def test_cus02_modificar_sin_cambiar_la_contrasena(self):
        vendedor = crear_usuario(Rol.VENDEDOR, self.sede)
        datos = datos_usuario(first_name="Valeria", last_name="Ríos", dni=vendedor.dni, sede=self.sede.pk,
                              contrasena="", confirmacion="")
        self.assertRedirects(self.client.post(reverse("core:usuario_modificar", args=[vendedor.pk]), datos),
                             reverse("core:usuarios"))
        vendedor.refresh_from_db()
        self.assertEqual(vendedor.first_name, "Valeria")
        self.assertTrue(vendedor.check_password(CLAVE_PRUEBA))


class Cus03SedesTest(TestCase):
    def setUp(self):
        self.client.force_login(crear_usuario(Rol.ADMINISTRADOR))

    def test_cus03_sede_nueva_nace_con_stock_0_de_todos_los_productos(self):
        producto = crear_producto()
        datos = {"codigo": "are", "nombre": "Phantom Arequipa", "direccion": "Av. Ejército 101", "ciudad": "Arequipa"}
        self.assertRedirects(self.client.post(reverse("core:sede_nueva"), datos), reverse("core:sedes"))
        sede = Sede.objects.get(codigo="ARE")   # el código se guarda en mayúsculas
        self.assertTrue(ProductoSede.objects.filter(producto=producto, sede=sede, stock=0).exists())

    def test_cus03_no_se_desactiva_con_vendedores_activos(self):
        sede = crear_sede()
        crear_usuario(Rol.VENDEDOR, sede)
        respuesta = self.client.post(reverse("core:sede_estado", args=[sede.pk]), follow=True)
        self.assertContains(respuesta, "tiene vendedores o almaceneros activos")
        sede.refresh_from_db()
        self.assertTrue(sede.activo)


class Cus09ProveedoresTest(TestCase):
    def setUp(self):
        self.client.force_login(crear_usuario(Rol.COMPRAS))
        self.url = reverse("compras:proveedor_nuevo")
        self.datos = {"ruc": "20512345678", "razon_social": "Distribuidora Gamer SAC", "direccion": "",
                      "telefono": "(044) 123-456", "correo": "ventas@gamer.pe", "contacto": "Pedro Ruiz"}

    def test_cus09_registrar_y_ruc_repetido_o_invalido(self):
        self.assertRedirects(self.client.post(self.url, self.datos), reverse("compras:proveedores"))
        repetido = self.client.post(self.url, self.datos)
        self.assertEqual(repetido.context["formulario"].errors["ruc"], ["Ya existe un proveedor con ese RUC."])
        invalido = self.client.post(self.url, {**self.datos, "ruc": "2051234"})
        self.assertEqual(invalido.context["formulario"].errors["ruc"], ["El RUC debe tener 11 dígitos."])
        self.assertEqual(Proveedor.objects.count(), 1)

    def test_cus09_solo_compras(self):
        self.client.force_login(crear_usuario(Rol.ADMINISTRADOR, username="adm"))
        self.assertEqual(self.client.post(self.url, self.datos).status_code, 403)
