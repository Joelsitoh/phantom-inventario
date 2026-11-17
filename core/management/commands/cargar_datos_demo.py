"""Datos de demostración (PLAN_SISTEMA sección 9). Se puede ejecutar varias veces sin duplicar.

    python manage.py cargar_datos_demo

Carga: 5 sedes (dos en Lima), 12 usuarios (uno por persona: inicial del nombre + primer apellido),
5 categorías, 21 productos,
su stock inicial con registrar_ajuste() motivo «inventario inicial» (CUS20), 3 proveedores,
5 clientes y 2 solicitudes de reposición pendientes (para demostrar CUS14 y CUS16).

Las credenciales de prueba se documentan en sistema/README.md. NO usar en producción real.
"""

from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from catalogo.models import Categoria, Plataforma, Producto
from compras.models import EstadoSolicitud, Proveedor, SolicitudReposicion
from core.models import Rol, Sede, Usuario
from inventario.models import MotivoAjuste, MovimientoInventario, TipoMovimiento
from inventario.services import asegurar_existencias_de_producto, registrar_ajuste
from ventas.models import Cliente

CLAVE_DEMO = "Phantom.2026"

SEDES = [
    # codigo, nombre, direccion, ciudad
    ("TRU", "Phantom Trujillo", "Av. España 1250", "Trujillo"),
    ("CIX", "Phantom Chiclayo", "Av. Balta 830", "Chiclayo"),
    ("PIU", "Phantom Piura", "Av. Grau 455", "Piura"),
    # Una ciudad puede tener varias tiendas: cada tienda es una sede con su propio almacén.
    ("LJP", "Phantom Jockey Plaza", "Av. Javier Prado Este 4200, Santiago de Surco", "Lima"),
    ("LPN", "Phantom Plaza Norte", "Av. Alfredo Mendiola 1400, Independencia", "Lima"),
]

USUARIOS = [
    # usuario (inicial del nombre + primer apellido, sin tildes ni ñ), nombres, apellidos, dni, rol, código de sede
    # Administradores: los 3 integrantes del equipo (en una empresa real hay más de uno, para no depender de una persona).
    ("jmarinas", "Joel", "Mariñas Rios", "70000001", Rol.ADMINISTRADOR, None),
    ("xamador", "Xiomara", "Amador Contreras", "70000003", Rol.ADMINISTRADOR, None),
    ("jroque", "Jean", "Roque Saavedra", "70000004", Rol.ADMINISTRADOR, None),
    ("cmendoza", "Carlos", "Mendoza Paz", "70000002", Rol.COMPRAS, None),
    ("vrios", "Valeria", "Ríos Castro", "70000011", Rol.VENDEDOR, "TRU"),
    ("lvega", "Luis", "Vega Torres", "70000012", Rol.ALMACENERO, "TRU"),
    ("mchavez", "María", "Chávez León", "70000021", Rol.VENDEDOR, "CIX"),
    ("jquispe", "Jorge", "Quispe Rojas", "70000022", Rol.ALMACENERO, "CIX"),
    ("sramos", "Sofía", "Ramos Díaz", "70000031", Rol.VENDEDOR, "PIU"),
    ("dflores", "Diego", "Flores Silva", "70000032", Rol.ALMACENERO, "PIU"),
    ("rparedes", "Renzo", "Paredes Huamán", "70000041", Rol.VENDEDOR, "LJP"),
    ("lcampos", "Lucía", "Campos Arce", "70000042", Rol.ALMACENERO, "LJP"),
    ("ktorres", "Kevin", "Torres Salas", "70000051", Rol.VENDEDOR, "LPN"),
    ("gnunez", "Gabriela", "Núñez Ortiz", "70000052", Rol.ALMACENERO, "LPN"),
]

# Nombres de usuario de versiones anteriores (por rol): se renombran para no perder su historial.
# «asalazar» (administradora de ejemplo) pasa a ser «jmarinas»: el mismo registro, sin perder su historial.
RENOMBRES = {"admin": "asalazar", "asalazar": "jmarinas", "compras": "cmendoza", "vendedor.tru": "vrios", "almacen.tru": "lvega",
             "vendedor.cix": "mchavez", "almacen.cix": "jquispe", "vendedor.piu": "sramos", "almacen.piu": "dflores"}

CATEGORIAS = [
    ("Videojuegos", "Juegos físicos para consolas y PC."),
    ("Consolas", "Consolas de sobremesa y portátiles."),
    ("Accesorios", "Controles, audífonos y otros periféricos."),
    ("Figuras coleccionables", "Figuras, amiibo y coleccionables."),
    ("Merchandising", "Ropa, tazas, mochilas y artículos de marca."),
]

P, X, N, PC, O = (Plataforma.PLAYSTATION, Plataforma.XBOX, Plataforma.NINTENDO_SWITCH, Plataforma.PC, Plataforma.OTRA)

PRODUCTOS = [
    # código, nombre, categoría, plataforma, marca, precio, costo, stock mínimo, stock inicial (TRU, CIX, PIU, LJP, LPN)
    ("7750000000017", "God of War Ragnarök", "Videojuegos", P, "Sony", "199.90", "140.00", 4, (12, 8, 6, 9, 7)),
    ("7750000000024", "Marvel's Spider-Man 2", "Videojuegos", P, "Sony", "269.90", "190.00", 4, (10, 3, 7, 8, 6)),
    ("7750000000031", "Halo Infinite", "Videojuegos", X, "Microsoft", "149.90", "100.00", 3, (2, 6, 5, 4, 3)),
    ("7750000000048", "Forza Horizon 5", "Videojuegos", X, "Microsoft", "179.90", "120.00", 3, (7, 5, 4, 5, 4)),
    ("7750000000055", "The Legend of Zelda: Tears of the Kingdom", "Videojuegos", N, "Nintendo", "299.90", "220.00", 5, (9, 11, 8, 10, 8)),
    ("7750000000062", "Mario Kart 8 Deluxe", "Videojuegos", N, "Nintendo", "249.90", "180.00", 5, (15, 9, 12, 12, 10)),
    ("7750000000079", "Elden Ring", "Videojuegos", PC, "Bandai Namco", "159.90", "110.00", 2, (5, 4, 3, 6, 2)),
    ("7750000000086", "PlayStation 5 Slim 1 TB", "Consolas", P, "Sony", "2499.00", "2050.00", 2, (1, 4, 3, 3, 2)),
    ("7750000000093", "Xbox Series S 512 GB", "Consolas", X, "Microsoft", "1499.00", "1200.00", 2, (4, 3, 2, 3, 2)),
    ("7750000000109", "Nintendo Switch OLED", "Consolas", N, "Nintendo", "1599.00", "1300.00", 2, (5, 6, 4, 4, 3)),
    ("7750000000116", "Control DualSense Blanco", "Accesorios", P, "Sony", "329.90", "250.00", 6, (14, 10, 9, 11, 9)),
    ("7750000000123", "Control inalámbrico Xbox Carbon Black", "Accesorios", X, "Microsoft", "279.90", "210.00", 6, (8, 7, 6, 7, 5)),
    ("7750000000130", "Joy-Con par Neón", "Accesorios", N, "Nintendo", "349.90", "270.00", 4, (6, 1, 5, 5, 4)),
    ("7750000000147", "Audífonos HyperX Cloud II", "Accesorios", PC, "HyperX", "399.90", "290.00", 3, (6, 4, 4, 5, 3)),
    ("7750000000154", "Funko Pop! Kratos", "Figuras coleccionables", O, "Funko", "79.90", "45.00", 5, (12, 9, 10, 14, 6)),
    ("7750000000161", "Figura amiibo Link", "Figuras coleccionables", N, "Nintendo", "89.90", "60.00", 4, (7, 6, 5, 6, 4)),
    ("7750000000178", "Funko Pop! Master Chief", "Figuras coleccionables", O, "Funko", "79.90", "45.00", 5, (9, 8, 11, 10, 7)),
    ("7750000000185", "Polo PlayStation Logo talla M", "Merchandising", P, "Sony", "69.90", "35.00", 5, (10, 12, 8, 9, 8)),
    ("7750000000192", "Taza Xbox Logo", "Merchandising", X, "Microsoft", "39.90", "18.00", 5, (11, 9, 0, 8, 6)),
    ("7750000000208", "Mochila Super Mario", "Merchandising", N, "Nintendo", "129.90", "80.00", 3, (5, 4, 6, 6, 5)),
    ("7750000000215", "Figura amiibo Pikachu", "Figuras coleccionables", N, "Nintendo", "89.90", "60.00", 4, (8, 7, 3, 7, 3)),
]

PROVEEDORES = [
    # RUC (ficticio), razón social, dirección, teléfono, correo, contacto
    ("20601111111", "Distribuidora Andina de Videojuegos S.A.C.", "Av. Argentina 2450, Lima", "(01) 425-1100",
     "ventas@andinagames.pe", "Patricia Gómez"),
    ("20602222222", "Importaciones Pixel S.A.C.", "Jr. Paruro 980, Lima", "(01) 330-2200",
     "pedidos@pixelimport.pe", "Ricardo Salinas"),
    ("20603333333", "Coleccionables del Norte E.I.R.L.", "Av. Larco 615, Trujillo", "(044) 221-330",
     "contacto@coleccionablesnorte.pe", "Milagros Díaz"),
]

CLIENTES = [
    ("DNI", "72345678", "Ana Lucía Torres Vega"),
    ("DNI", "70123456", "Bruno Castillo Díaz"),
    ("DNI", "74561238", "Camila Rojas Medina"),
    ("CE", "001234567", "Diego Fernández López"),
    ("RUC", "20604444444", "Inversiones Gamer Norte S.A.C."),
]

SOLICITUDES = [
    # código de sede, código de producto, cantidad (productos que quedan en stock mínimo)
    ("TRU", "7750000000031", 10),   # Halo Infinite en Trujillo
    ("CIX", "7750000000130", 8),    # Joy-Con par Neón en Chiclayo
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

        for anterior, nuevo in RENOMBRES.items():
            if not Usuario.objects.filter(username=nuevo).exists():
                Usuario.objects.filter(username=anterior).update(username=nuevo)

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
            # Stock inicial = ajuste positivo con motivo «inventario inicial» (CUS20, README 5.6), una sola vez.
            for codigo_sede, cantidad in zip(orden_sedes, iniciales):
                sede = sedes[codigo_sede]
                if cantidad > 0 and not MovimientoInventario.objects.filter(producto=producto, sede=sede).exists():
                    registrar_ajuste(almaceneros[codigo_sede], producto, TipoMovimiento.AJUSTE_POSITIVO,
                                     cantidad, MotivoAjuste.INVENTARIO_INICIAL)
                    cargados += 1
        self.stdout.write(f"Productos: {len(PRODUCTOS)} (stock inicial cargado en {cargados} combinaciones nuevas)")

        for ruc, razon, direccion, telefono, correo, contacto in PROVEEDORES:
            Proveedor.objects.update_or_create(ruc=ruc, defaults={
                "razon_social": razon, "direccion": direccion, "telefono": telefono, "correo": correo,
                "contacto": contacto, "activo": True})
        self.stdout.write(f"Proveedores: {len(PROVEEDORES)}")

        for tipo, numero, nombre in CLIENTES:
            Cliente.objects.update_or_create(tipo_documento=tipo, numero_documento=numero, defaults={"nombre": nombre})
        self.stdout.write(f"Clientes: {len(CLIENTES)}")

        nuevas = 0
        for codigo_sede, codigo_producto, cantidad in SOLICITUDES:
            sede, producto = sedes[codigo_sede], Producto.objects.get(codigo=codigo_producto)
            if not SolicitudReposicion.objects.filter(sede=sede, producto=producto).exists():
                # Se crea directo; el servicio registrar_solicitud (CUS15) llega en E7.
                solicitud = SolicitudReposicion.objects.create(
                    sede=sede, producto=producto, cantidad_solicitada=cantidad,
                    solicitante=almaceneros[codigo_sede], estado=EstadoSolicitud.PENDIENTE)
                solicitud.asignar_numero()
                nuevas += 1
        self.stdout.write(f"Solicitudes de reposición pendientes: {len(SOLICITUDES)} ({nuevas} nuevas)")
        self.stdout.write(self.style.SUCCESS("Datos de demostración cargados."))
