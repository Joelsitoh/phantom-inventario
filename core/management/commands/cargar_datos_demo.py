"""Datos de demostración (PLAN_SISTEMA sección 9). Se puede ejecutar varias veces sin duplicar.

    python manage.py cargar_datos_demo

Estado actual (E2): sedes y usuarios de cada rol.
Pendiente para E5: categorías, productos, stock inicial (con registrar_ajuste), proveedores,
clientes y solicitudes pendientes.

Las credenciales de prueba se documentan en sistema/README.md. NO usar en producción real.
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import Rol, Sede, Usuario

CLAVE_DEMO = "Phantom.2026"

SEDES = [
    # codigo, nombre, direccion, ciudad
    ("TRU", "Phantom Trujillo", "Av. España 1250", "Trujillo"),
    ("CIX", "Phantom Chiclayo", "Av. Balta 830", "Chiclayo"),
    ("PIU", "Phantom Piura", "Av. Grau 455", "Piura"),
]

USUARIOS = [
    # usuario, nombres, apellidos, dni, rol, código de sede
    ("admin", "Andrea", "Salazar Ruiz", "70000001", Rol.ADMINISTRADOR, None),
    ("compras", "Carlos", "Mendoza Paz", "70000002", Rol.COMPRAS, None),
    ("vendedor.tru", "Valeria", "Ríos Castro", "70000011", Rol.VENDEDOR, "TRU"),
    ("almacen.tru", "Luis", "Vega Torres", "70000012", Rol.ALMACENERO, "TRU"),
    ("vendedor.cix", "María", "Chávez León", "70000021", Rol.VENDEDOR, "CIX"),
    ("almacen.cix", "Jorge", "Quispe Rojas", "70000022", Rol.ALMACENERO, "CIX"),
    ("vendedor.piu", "Sofía", "Ramos Díaz", "70000031", Rol.VENDEDOR, "PIU"),
    ("almacen.piu", "Diego", "Flores Silva", "70000032", Rol.ALMACENERO, "PIU"),
]


class Command(BaseCommand):
    help = "Carga los datos de demostración de PHANTOM (no duplica si ya existen)."

    @transaction.atomic
    def handle(self, *args, **opciones):
        sedes = {}
        for codigo, nombre, direccion, ciudad in SEDES:
            sedes[codigo], _ = Sede.objects.update_or_create(
                codigo=codigo, defaults={"nombre": nombre, "direccion": direccion, "ciudad": ciudad, "activo": True},
            )
        self.stdout.write(f"Sedes: {len(sedes)}")

        for username, nombres, apellidos, dni, rol, sede in USUARIOS:
            usuario, creado = Usuario.objects.update_or_create(
                username=username,
                defaults={"first_name": nombres, "last_name": apellidos, "dni": dni, "rol": rol,
                          "sede": sedes[sede] if sede else None, "is_active": True},
            )
            if creado:
                usuario.set_password(CLAVE_DEMO)
                usuario.save(update_fields=["password"])
        self.stdout.write(f"Usuarios: {len(USUARIOS)} (contraseña inicial en sistema/README.md)")
        self.stdout.write(self.style.SUCCESS("Datos de demostración cargados."))
