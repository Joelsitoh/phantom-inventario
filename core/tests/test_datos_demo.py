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
