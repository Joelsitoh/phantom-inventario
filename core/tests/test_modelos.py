"""E1 – La base de datos rechaza los datos que rompen las reglas (restricciones UNIQUE y CHECK)."""

from django.db import IntegrityError, transaction
from django.test import TestCase

from core.models import Rol, Usuario

from .ayudantes import crear_sede, crear_usuario


class RestriccionesUsuarioTest(TestCase):
    def test_e1_vendedor_sin_sede_rechazado(self):
        # RN14: Vendedor y Almacenero siempre tienen sede.
        for rol in (Rol.VENDEDOR, Rol.ALMACENERO):
            with self.subTest(rol=rol), self.assertRaises(IntegrityError), transaction.atomic():
                crear_usuario(rol, sede=None, username=f"sin_sede_{rol}")

    def test_e1_administrador_y_compras_sin_sede_permitido(self):
        crear_usuario(Rol.ADMINISTRADOR)
        crear_usuario(Rol.COMPRAS)
        self.assertEqual(Usuario.objects.count(), 2)

    def test_e1_dni_duplicado_rechazado(self):
        crear_usuario(Rol.ADMINISTRADOR, dni="12345678")
        with self.assertRaises(IntegrityError), transaction.atomic():
            crear_usuario(Rol.COMPRAS, dni="12345678")

    def test_e1_dni_que_no_tiene_8_digitos_rechazado(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            crear_usuario(Rol.ADMINISTRADOR, dni="1234")

    def test_e1_rol_inexistente_rechazado(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            crear_usuario("GERENTE")

    def test_e1_codigo_de_sede_duplicado_rechazado(self):
        crear_sede("TRU")
        with self.assertRaises(IntegrityError), transaction.atomic():
            crear_sede("TRU", "Otra")

    def test_e1_contrasena_se_guarda_cifrada(self):
        # RNF01
        usuario = crear_usuario(Rol.ADMINISTRADOR)
        self.assertTrue(usuario.password.startswith("pbkdf2_sha256$"))

    def test_e1_superusuario_nace_como_administrador(self):
        su = Usuario.objects.create_superuser("soporte", "soporte@phantom.pe", "x", dni="87654321")
        self.assertEqual(su.rol, Rol.ADMINISTRADOR)
