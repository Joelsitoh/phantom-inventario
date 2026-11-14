"""E2 – CUS01 Iniciar/cerrar sesión, permisos por rol (RNF02, RNF03, RF03) y páginas de error."""

from datetime import timedelta

from django.conf import settings
from django.contrib.sessions.models import Session
from django.test import RequestFactory, TestCase
from django.urls import URLPattern, URLResolver, get_resolver, resolve, reverse
from django.utils import timezone

from core.models import Rol
from core.permisos import MENU, opciones_de_menu, rol_requerido

from .ayudantes import CLAVE_PRUEBA, crear_sede, crear_usuarios_por_rol

URL_LOGIN = reverse("core:iniciar_sesion")
APPS_PROPIAS = ("core", "catalogo", "inventario", "ventas", "compras", "reportes")
VISTAS_SIN_ROL = {"core:iniciar_sesion", "core:cerrar_sesion"}  # login (público) y logout (solo cierra)


PARAMETROS = {}  # nombre de URL -> argumentos de ejemplo (ej. pk=1)


def urls_del_sistema():
    """Nombres de todas las URLs de las apps propias (ej. 'ventas:registrar_venta')."""
    nombres = []
    for grupo in get_resolver().url_patterns:
        if isinstance(grupo, URLResolver) and grupo.namespace in APPS_PROPIAS:
            for patron in grupo.url_patterns:
                if isinstance(patron, URLPattern) and patron.name:
                    nombre = f"{grupo.namespace}:{patron.name}"
                    PARAMETROS[nombre] = {clave: 1 for clave in patron.pattern.converters}
                    nombres.append(nombre)
    return nombres


def url_de(nombre):
    return reverse(nombre, kwargs=PARAMETROS.get(nombre) or None)


class Cus01IniciarSesionTest(TestCase):
    def setUp(self):
        self.sede = crear_sede()
        self.usuarios = crear_usuarios_por_rol(self.sede)

    def test_cus01_basico_inicia_sesion_y_muestra_principal(self):
        respuesta = self.client.post(URL_LOGIN, {"username": "vendedor", "password": CLAVE_PRUEBA}, follow=True)
        self.assertRedirects(respuesta, reverse("core:principal"))
        self.assertContains(respuesta, "Hola, Vendedor")
        self.assertContains(respuesta, "Trujillo")  # su sede (RN14)

    def test_cus01_administrador_ve_todas_las_sedes(self):
        self.client.force_login(self.usuarios[Rol.ADMINISTRADOR])
        self.assertContains(self.client.get(reverse("core:principal")), "Todas las sedes")

    def test_cus01_usuario_sin_distinguir_mayusculas(self):
        respuesta = self.client.post(URL_LOGIN, {"username": " VENDEDOR ", "password": CLAVE_PRUEBA}, follow=True)
        self.assertRedirects(respuesta, reverse("core:principal"))
        self.client.logout()
        respuesta = self.client.post(URL_LOGIN, {"username": "vendedor", "password": CLAVE_PRUEBA.upper()})
        self.assertContains(respuesta, "Usuario o contraseña incorrectos")   # la contraseña sí distingue

    def test_cus01_contrasena_incorrecta(self):
        respuesta = self.client.post(URL_LOGIN, {"username": "vendedor", "password": "otra"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Usuario o contraseña incorrectos")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_cus01_usuario_desactivado_no_entra(self):
        usuario = self.usuarios[Rol.VENDEDOR]
        usuario.is_active = False
        usuario.save()
        respuesta = self.client.post(URL_LOGIN, {"username": "vendedor", "password": CLAVE_PRUEBA})
        self.assertContains(respuesta, "Usuario o contraseña incorrectos")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_cus01_cerrar_sesion(self):
        self.client.force_login(self.usuarios[Rol.ALMACENERO])
        respuesta = self.client.post(reverse("core:cerrar_sesion"), follow=True)
        self.assertRedirects(respuesta, URL_LOGIN)
        self.assertContains(respuesta, "Sesión cerrada correctamente")
        self.assertRedirects(self.client.get(reverse("core:principal")), f"{URL_LOGIN}?next=/")

    def test_cus01_ya_con_sesion_el_login_lleva_a_principal(self):
        self.client.force_login(self.usuarios[Rol.COMPRAS])
        self.assertRedirects(self.client.get(URL_LOGIN), reverse("core:principal"))


class SesionObligatoriaTest(TestCase):
    """RNF02: sin sesión no se entra a ninguna pantalla; la sesión vence a los 30 minutos sin actividad."""

    def test_rnf02_sin_sesion_redirige_al_login(self):
        for nombre in urls_del_sistema():
            if nombre == "core:iniciar_sesion":
                continue
            with self.subTest(url=nombre):
                url = url_de(nombre)
                respuesta = self.client.get(url)
                self.assertEqual(respuesta.status_code, 302)
                self.assertTrue(respuesta["Location"].startswith(URL_LOGIN))

    def test_rnf02_configuracion_30_minutos_de_inactividad(self):
        self.assertEqual(settings.SESSION_COOKIE_AGE, 30 * 60)
        self.assertTrue(settings.SESSION_SAVE_EVERY_REQUEST)

    def test_rnf02_sesion_vencida_vuelve_a_pedir_login(self):
        usuario = crear_usuarios_por_rol(crear_sede())[Rol.VENDEDOR]
        self.client.post(URL_LOGIN, {"username": usuario.username, "password": CLAVE_PRUEBA})
        self.assertEqual(self.client.session.get_expiry_age(), 1800)
        self.assertEqual(self.client.get(reverse("core:principal")).status_code, 200)
        # Simula 31 minutos sin actividad: la sesión guardada ya venció.
        Session.objects.filter(session_key=self.client.session.session_key).update(
            expire_date=timezone.now() - timedelta(minutes=1)
        )
        respuesta = self.client.get(reverse("core:principal"))
        self.assertRedirects(respuesta, f"{URL_LOGIN}?next=/")


class PermisosPorRolTest(TestCase):
    """RNF03: el rol se valida en cada vista; RF03: el menú muestra solo las opciones del rol."""

    def setUp(self):
        self.usuarios = crear_usuarios_por_rol(crear_sede())

    def test_rnf03_cada_rol_entra_solo_a_sus_pantallas(self):
        for opcion in MENU:
            url = reverse(opcion.url)
            for rol, usuario in self.usuarios.items():
                with self.subTest(opcion=opcion.texto, rol=rol):
                    self.client.force_login(usuario)
                    respuesta = self.client.get(url)
                    esperado = 200 if rol in opcion.roles else 403
                    self.assertEqual(respuesta.status_code, esperado)
                    if esperado == 403:
                        self.assertContains(respuesta, "No tiene permiso", status_code=403)

    def test_rnf03_el_menu_y_los_decoradores_dicen_lo_mismo(self):
        for opcion in MENU:
            with self.subTest(opcion=opcion.texto):
                vista = resolve(reverse(opcion.url)).func
                self.assertEqual(set(vista.roles_permitidos), set(opcion.roles))

    def test_rnf03_toda_vista_del_sistema_tiene_rol_requerido(self):
        for nombre in urls_del_sistema():
            if nombre in VISTAS_SIN_ROL:
                continue
            with self.subTest(url=nombre):
                self.assertTrue(hasattr(resolve(url_de(nombre)).func, "roles_permitidos"),
                                f"{nombre} no tiene @rol_requerido")

    def test_rf03_cada_rol_ve_solo_su_menu(self):
        for rol, usuario in self.usuarios.items():
            self.client.force_login(usuario)
            pagina = self.client.get(reverse("core:principal")).content.decode()
            for opcion in MENU:
                with self.subTest(rol=rol, opcion=opcion.texto):
                    enlace = f'href="{reverse(opcion.url)}"'
                    if rol in opcion.roles:
                        self.assertIn(enlace, pagina)
                    else:
                        self.assertNotIn(enlace, pagina)

    def test_rf03_menu_esperado_por_rol(self):
        textos = {rol: [o["texto"] for _, ops in opciones_de_menu(u) for o in ops] for rol, u in self.usuarios.items()}
        self.assertIn("Registrar venta", textos[Rol.VENDEDOR])
        self.assertNotIn("Productos", textos[Rol.VENDEDOR])
        self.assertIn("Ajuste de inventario", textos[Rol.ALMACENERO])
        self.assertIn("Órdenes de compra", textos[Rol.COMPRAS])
        self.assertIn("Reportes de inventario", textos[Rol.ADMINISTRADOR])
        self.assertNotIn("Registrar venta", textos[Rol.ADMINISTRADOR])
        for rol in self.usuarios:
            self.assertIn("Consultar stock", textos[rol])  # CUS10 lo ven todos

    def test_rnf03_decorador_sin_sesion_redirige(self):
        from django.contrib.auth.models import AnonymousUser

        @rol_requerido(Rol.ADMINISTRADOR)
        def vista(request):
            return None

        peticion = RequestFactory().get("/cualquiera/")
        peticion.user = AnonymousUser()
        self.assertEqual(vista(peticion).status_code, 302)

    def test_panel_admin_no_es_para_los_roles(self):
        # /admin queda solo para el superusuario (herramienta técnica).
        self.client.force_login(self.usuarios[Rol.ADMINISTRADOR])
        respuesta = self.client.get("/admin/")
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn("/admin/login/", respuesta["Location"])


class PaginasDeErrorTest(TestCase):
    def test_pagina_404(self):
        self.client.force_login(crear_usuarios_por_rol(crear_sede())[Rol.VENDEDOR])
        respuesta = self.client.get("/no-existe/")
        self.assertContains(respuesta, "Página no encontrada", status_code=404)

    def test_pagina_404_sin_sesion(self):
        respuesta = self.client.get("/no-existe/")
        self.assertContains(respuesta, "Página no encontrada", status_code=404)
        self.assertContains(respuesta, "Iniciar sesión", status_code=404)


class FaviconTest(TestCase):
    def test_favicon_sin_sesion_lleva_al_logo(self):
        respuesta = self.client.get("/favicon.ico")
        self.assertEqual(respuesta.status_code, 301)
        self.assertTrue(respuesta["Location"].endswith("img/logo.svg"))
