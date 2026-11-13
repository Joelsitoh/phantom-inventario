"""Datos de demostración (PLAN_SISTEMA sección 9). Se puede ejecutar varias veces sin duplicar.

    python manage.py cargar_datos_demo

Estado actual (E3): sedes, usuarios de cada rol, categorías, 21 productos y su stock inicial.
Pendiente para E5: proveedores, clientes y solicitudes pendientes; y cambiar la carga del
stock inicial para que use registrar_ajuste() (CUS20) en vez de actualizar_stock() directo.

Las credenciales de prueba se documentan en sistema/README.md. NO usar en producción real.
"""

from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from catalogo.models import Categoria, Plataforma, Producto
from core.models import Rol, Sede, Usuario
from inventario.models import MotivoAjuste, MovimientoInventario, TipoMovimiento
from inventario.services import actualizar_stock, asegurar_existencias_de_producto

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

CATEGORIAS = [
    ("Videojuegos", "Juegos físicos para consolas y PC."),
    ("Consolas", "Consolas de sobremesa y portátiles."),
    ("Accesorios", "Controles, audífonos y otros periféricos."),
    ("Figuras coleccionables", "Figuras, amiibo y coleccionables."),
    ("Merchandising", "Ropa, tazas, mochilas y artículos de marca."),
]

P, X, N, PC, O = (Plataforma.PLAYSTATION, Plataforma.XBOX, Plataforma.NINTENDO_SWITCH, Plataforma.PC, Plataforma.OTRA)

PRODUCTOS = [
    # código, nombre, categoría, plataforma, marca, precio, costo, stock mínimo, stock inicial (TRU, CIX, PIU)
    ("7750000000017", "God of War Ragnarök", "Videojuegos", P, "Sony", "199.90", "140.00", 4, (12, 8, 6)),
    ("7750000000024", "Marvel's Spider-Man 2", "Videojuegos", P, "Sony", "269.90", "190.00", 4, (10, 3, 7)),
    ("7750000000031", "Halo Infinite", "Videojuegos", X, "Microsoft", "149.90", "100.00", 3, (2, 6, 5)),
    ("7750000000048", "Forza Horizon 5", "Videojuegos", X, "Microsoft", "179.90", "120.00", 3, (7, 5, 4)),
    ("7750000000055", "The Legend of Zelda: Tears of the Kingdom", "Videojuegos", N, "Nintendo", "299.90", "220.00", 5, (9, 11, 8)),
    ("7750000000062", "Mario Kart 8 Deluxe", "Videojuegos", N, "Nintendo", "249.90", "180.00", 5, (15, 9, 12)),
    ("7750000000079", "Elden Ring", "Videojuegos", PC, "Bandai Namco", "159.90", "110.00", 2, (5, 4, 3)),
    ("7750000000086", "PlayStation 5 Slim 1 TB", "Consolas", P, "Sony", "2499.00", "2050.00", 2, (1, 4, 3)),
    ("7750000000093", "Xbox Series S 512 GB", "Consolas", X, "Microsoft", "1499.00", "1200.00", 2, (4, 3, 2)),
    ("7750000000109", "Nintendo Switch OLED", "Consolas", N, "Nintendo", "1599.00", "1300.00", 2, (5, 6, 4)),
    ("7750000000116", "Control DualSense Blanco", "Accesorios", P, "Sony", "329.90", "250.00", 6, (14, 10, 9)),
    ("7750000000123", "Control inalámbrico Xbox Carbon Black", "Accesorios", X, "Microsoft", "279.90", "210.00", 6, (8, 7, 6)),
    ("7750000000130", "Joy-Con par Neón", "Accesorios", N, "Nintendo", "349.90", "270.00", 4, (6, 1, 5)),
    ("7750000000147", "Audífonos HyperX Cloud II", "Accesorios", PC, "HyperX", "399.90", "290.00", 3, (6, 4, 4)),
    ("7750000000154", "Funko Pop! Kratos", "Figuras coleccionables", O, "Funko", "79.90", "45.00", 5, (12, 9, 10)),
    ("7750000000161", "Figura amiibo Link", "Figuras coleccionables", N, "Nintendo", "89.90", "60.00", 4, (7, 6, 5)),
    ("7750000000178", "Funko Pop! Master Chief", "Figuras coleccionables", O, "Funko", "79.90", "45.00", 5, (9, 8, 11)),
    ("7750000000185", "Polo PlayStation Logo talla M", "Merchandising", P, "Sony", "69.90", "35.00", 5, (10, 12, 8)),
    ("7750000000192", "Taza Xbox Logo", "Merchandising", X, "Microsoft", "39.90", "18.00", 5, (11, 9, 0)),
    ("7750000000208", "Mochila Super Mario", "Merchandising", N, "Nintendo", "129.90", "80.00", 3, (5, 4, 6)),
    ("7750000000215", "Figura amiibo Pikachu", "Figuras coleccionables", N, "Nintendo", "89.90", "60.00", 4, (8, 7, 3)),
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

        almaceneros = {}
        for username, nombres, apellidos, dni, rol, sede in USUARIOS:
            usuario, creado = Usuario.objects.update_or_create(
                username=username,
                defaults={"first_name": nombres, "last_name": apellidos, "dni": dni, "rol": rol,
                          "sede": sedes[sede] if sede else None, "is_active": True},
            )
            if creado:
                usuario.set_password(CLAVE_DEMO)
                usuario.save(update_fields=["password"])
            if rol == Rol.ALMACENERO:
                almaceneros[sede] = usuario
        self.stdout.write(f"Usuarios: {len(USUARIOS)} (contraseña inicial en sistema/README.md)")

        categorias = {}
        for nombre, descripcion in CATEGORIAS:
            categorias[nombre], _ = Categoria.objects.update_or_create(
                nombre=nombre, defaults={"descripcion": descripcion, "activo": True},
            )
        self.stdout.write(f"Categorías: {len(categorias)}")

        cargados = 0
        orden_sedes = [c for c, *_ in SEDES]
        for codigo, nombre, categoria, plataforma, marca, precio, costo, minimo, iniciales in PRODUCTOS:
            producto, _ = Producto.objects.update_or_create(
                codigo=codigo,
                defaults={"nombre": nombre, "categoria": categorias[categoria], "plataforma": plataforma,
                          "marca": marca, "precio_venta": Decimal(precio), "costo": Decimal(costo),
                          "stock_minimo": minimo, "activo": True},
            )
            asegurar_existencias_de_producto(producto)
            # Stock inicial = ajuste positivo con motivo «inventario inicial» (README 5.6), una sola vez.
            for codigo_sede, cantidad in zip(orden_sedes, iniciales):
                sede = sedes[codigo_sede]
                if cantidad > 0 and not MovimientoInventario.objects.filter(producto=producto, sede=sede).exists():
                    actualizar_stock(producto, sede, cantidad, TipoMovimiento.AJUSTE_POSITIVO,
                                     almaceneros[codigo_sede], "AJUSTE", MotivoAjuste.INVENTARIO_INICIAL)
                    cargados += 1
        self.stdout.write(f"Productos: {len(PRODUCTOS)} (stock inicial cargado en {cargados} combinaciones nuevas)")
        self.stdout.write(self.style.SUCCESS("Datos de demostración cargados."))
