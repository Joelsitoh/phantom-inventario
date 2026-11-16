"""Servicios de la app core (capa de control: las reglas del negocio van aquí, no en las vistas).

i_Principal, CUS02 Gestionar usuarios y CUS03 Gestionar sedes.
"""

import re

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q

from .errores import DatosNoValidos, ErrorDeNegocio
from .models import ROLES_CON_SEDE, Rol, Sede, Usuario
from .permisos import opciones_de_menu


def datos_pantalla_principal(usuario):
    """i_Principal: resumen del día según el rol (CUS01, RF03, RN14).

    El menú lateral ya lleva a cada módulo; el inicio no lo repite. Muestra lo que el usuario
    necesita al empezar: cifras del día, lo que tiene pendiente (cada cifra lleva a su pantalla)
    y lo último que pasó.
    """
    from datetime import datetime, time

    from django.db.models import Count, F, Sum
    from django.urls import reverse
    from django.utils import timezone

    from catalogo.models import Producto
    from compras.models import EstadoSolicitud, OrdenCompra, SolicitudReposicion
    from compras.services import ESTADOS_EN_CURSO
    from inventario.models import EstadoTransferencia, MovimientoInventario, ProductoSede, Transferencia
    from inventario.services import alertas_stock_minimo, es_entrada
    from ventas.models import ComprobanteVenta

    hoy = timezone.localdate()
    desde_hoy = timezone.make_aware(datetime.combine(hoy, time.min))
    sede = usuario.sede
    rol = usuario.rol

    def dato(etiqueta, valor, detalle, url, pendiente=False):
        return {"etiqueta": etiqueta, "valor": valor, "detalle": detalle, "url": url, "atencion": pendiente and valor > 0}

    def ventas(consulta):
        r = consulta.filter(fecha__gte=desde_hoy).aggregate(n=Count("id"), total=Sum("total"))
        return r["n"], r["total"] or 0

    def en_minimo(sedes=None):
        filas = ProductoSede.objects.filter(producto__activo=True, sede__activo=True, stock__lte=F("producto__stock_minimo"))
        return filas.filter(sede=sedes).count() if sedes else filas.count()

    def sin_atender(alertas):
        return sum(1 for a in alertas if not a["solicitud"] and not a["cubierta"])

    def movimientos(consulta):
        return [{"titulo": m.producto.nombre, "detalle": f"{m.get_tipo_display()}, {m.sede.nombre}",
                 "valor": f"{'+' if es_entrada(m.tipo) else '−'}{abs(m.cantidad)}", "positivo": es_entrada(m.tipo),
                 "fecha": m.fecha_hora, "url": None}
                for m in consulta.select_related("producto", "sede").order_by("-fecha_hora", "-id")[:5]]

    url_mov = reverse("inventario:movimientos")
    dia = f"?desde={hoy.isoformat()}&hasta={hoy.isoformat()}"
    accion, datos, recientes = None, [], {"titulo": "", "filas": [], "url": None, "vacio": ""}

    if rol == "ADMINISTRADOR":
        n, total = ventas(ComprobanteVenta.objects.all())
        datos = [
            dato("Ventas de hoy", n, f"S/ {total:,.2f} en todas las sedes", f"{url_mov}{dia}&tipo=SALIDA_VENTA"),
            dato("En stock mínimo", en_minimo(), "productos por sede", f"{reverse('reportes:reportes')}?tipo=MINIMO&sede=", True),
            dato("Movimientos de hoy", MovimientoInventario.objects.filter(fecha_hora__gte=desde_hoy).count(),
                 "entradas y salidas", f"{url_mov}{dia}"),
            dato("Productos activos", Producto.objects.filter(activo=True).count(), "en el catálogo", reverse("catalogo:productos")),
        ]
        accion = {"texto": "Generar reporte", "icono": "bi-bar-chart", "url": reverse("reportes:reportes")}
        recientes = {"titulo": "Últimos movimientos", "filas": movimientos(MovimientoInventario.objects.all()),
                     "url": url_mov, "vacio": "Todavía no hay movimientos."}

    elif rol == "VENDEDOR":
        mias, total_mias = ventas(ComprobanteVenta.objects.filter(vendedor=usuario))
        de_sede, total_sede = ventas(ComprobanteVenta.objects.filter(sede=sede))
        datos = [
            dato("Tus ventas de hoy", mias, f"S/ {total_mias:,.2f}", None),
            dato("Ventas de la sede hoy", de_sede, f"S/ {total_sede:,.2f}", None),
            dato("En stock mínimo", en_minimo(sede), "productos en tu sede", reverse("inventario:consultar_stock"), True),
        ]
        accion = {"texto": "Registrar venta", "icono": "bi-cart-plus", "url": reverse("ventas:registrar_venta")}
        recientes = {"titulo": "Tus últimas ventas", "url": None, "vacio": "Todavía no registras ventas.",
                     "filas": [{"titulo": c.numero, "detalle": c.cliente.nombre if c.cliente_id else "", "valor": f"S/ {c.total:,.2f}",
                                "positivo": None, "fecha": c.fecha, "url": reverse("ventas:comprobante", args=[c.pk])}
                               for c in ComprobanteVenta.objects.filter(vendedor=usuario).select_related("cliente")[:5]]}

    elif rol == "ALMACENERO":
        datos = [
            dato("Alertas sin atender", sin_atender(alertas_stock_minimo(usuario)), "en stock mínimo, sin pedir",
                 reverse("inventario:alertas"), True),
            dato("Órdenes por recibir", OrdenCompra.objects.filter(sede_destino=sede, estado__in=ESTADOS_EN_CURSO).count(),
                 "de los proveedores", reverse("compras:recepcion"), True),
            dato("Transferencias por recibir",
                 Transferencia.objects.filter(sede_destino=sede, estado=EstadoTransferencia.ENVIADA).count(),
                 "de otras sedes", reverse("inventario:transferencias"), True),
            dato("Solicitudes pendientes",
                 SolicitudReposicion.objects.filter(sede=sede, estado=EstadoSolicitud.PENDIENTE).count(),
                 "esperando orden de compra", reverse("compras:solicitudes")),
        ]
        recientes = {"titulo": f"Últimos movimientos de {sede.nombre}", "url": url_mov, "vacio": "Todavía no hay movimientos.",
                     "filas": movimientos(MovimientoInventario.objects.filter(sede=sede))}

    elif rol == "COMPRAS":
        datos = [
            dato("Solicitudes pendientes", SolicitudReposicion.objects.filter(estado=EstadoSolicitud.PENDIENTE).count(),
                 "de todas las sedes", reverse("compras:orden_nueva"), True),
            dato("Alertas sin atender", sin_atender(alertas_stock_minimo(usuario)), "en stock mínimo, sin pedir",
                 reverse("inventario:alertas"), True),
            dato("Órdenes en curso", OrdenCompra.objects.filter(estado__in=ESTADOS_EN_CURSO).count(),
                 "emitidas o recibidas en parte", reverse("compras:ordenes")),
        ]
        accion = {"texto": "Nueva orden de compra", "icono": "bi-plus-lg", "url": reverse("compras:orden_nueva")}
        recientes = {"titulo": "Últimas órdenes de compra", "url": reverse("compras:ordenes"), "vacio": "Todavía no hay órdenes.",
                     "filas": [{"titulo": o.numero, "detalle": f"{o.proveedor.razon_social}, para {o.sede_destino.nombre}",
                                "valor": o.get_estado_display(), "positivo": None, "fecha": o.fecha,
                                "url": reverse("compras:orden_detalle", args=[o.pk])}
                               for o in OrdenCompra.objects.select_related("proveedor", "sede_destino").order_by("-fecha", "-id")[:5]]}

    return {
        "nombre": usuario.first_name or usuario.username,
        "rol": usuario.get_rol_display(),
        "sede": "Todas las sedes" if usuario.ve_todas_las_sedes else sede.nombre,
        "alcance": "toda la cadena" if usuario.ve_todas_las_sedes else sede.nombre,
        "hoy": hoy, "datos": datos, "accion": accion, "recientes": recientes,
    }


def filtrar_por_estado(consulta, estado, campo="activo"):
    """Filtro común de los listados: «todos», «activos» o «inactivos»."""
    if estado == "activos":
        return consulta.filter(**{campo: True})
    if estado == "inactivos":
        return consulta.filter(**{campo: False})
    return consulta


# ---------------------------------------------------------------------------
# CUS03 Gestionar sedes
# ---------------------------------------------------------------------------

def listar_sedes(texto="", estado="todos"):
    sedes = Sede.objects.all()
    if texto:
        sedes = sedes.filter(Q(codigo__unaccent__icontains=texto) | Q(nombre__unaccent__icontains=texto) | Q(ciudad__unaccent__icontains=texto))
    return filtrar_por_estado(sedes, estado)


def _validar_datos_sede(datos):
    for campo, nombre in (("nombre", "el nombre"), ("direccion", "la dirección"), ("ciudad", "la ciudad")):
        if not (datos.get(campo) or "").strip():
            raise DatosNoValidos(f"Ingrese {nombre}.", campo=campo)


def registrar_sede(datos, usuario):
    """RNF12: una sede nueva es un dato, no requiere tocar el código. Nace con stock 0 de todos los productos."""
    from inventario.services import asegurar_existencias_de_sede  # import aquí: inventario depende de core

    codigo = (datos.get("codigo") or "").strip().upper()
    if not codigo:
        raise DatosNoValidos("Ingrese el código.", campo="codigo")
    _validar_datos_sede(datos)
    if Sede.objects.filter(codigo__iexact=codigo).exists():
        raise DatosNoValidos("Ya existe una sede con ese código.", campo="codigo")
    try:
        with transaction.atomic():
            sede = Sede.objects.create(codigo=codigo, nombre=datos["nombre"].strip(),
                                       direccion=datos["direccion"].strip(), ciudad=datos["ciudad"].strip(), activo=True)
            asegurar_existencias_de_sede(sede)
    except IntegrityError:
        raise DatosNoValidos("Ya existe una sede con ese código.", campo="codigo")
    return sede


def modificar_sede(sede, datos, usuario):
    """El código no se cambia (identifica a la sede en los documentos)."""
    _validar_datos_sede(datos)
    sede.nombre = datos["nombre"].strip()
    sede.direccion = datos["direccion"].strip()
    sede.ciudad = datos["ciudad"].strip()
    sede.save(update_fields=["nombre", "direccion", "ciudad"])
    return sede


def cambiar_estado_sede(sede, activo, usuario):
    """Regla: no se desactiva una sede que todavía tiene vendedores o almaceneros activos asignados."""
    if not activo and sede.usuarios.filter(is_active=True, rol__in=ROLES_CON_SEDE).exists():
        raise ErrorDeNegocio(
            f"No se puede desactivar {sede}: tiene vendedores o almaceneros activos. Reasígnelos o desactívelos primero."
        )
    sede.activo = activo
    sede.save(update_fields=["activo"])
    return sede


# ---------------------------------------------------------------------------
# CUS02 Gestionar usuarios
# ---------------------------------------------------------------------------

def listar_usuarios(texto="", estado="todos"):
    usuarios = Usuario.objects.select_related("sede")
    if texto:
        usuarios = usuarios.filter(Q(username__unaccent__icontains=texto) | Q(first_name__unaccent__icontains=texto)
                                   | Q(last_name__unaccent__icontains=texto) | Q(dni__unaccent__icontains=texto))
    return filtrar_por_estado(usuarios, estado, campo="is_active")


def _validar_datos_usuario(datos, actual=None):
    for campo, nombre in (("first_name", "los nombres"), ("last_name", "los apellidos")):
        if not (datos.get(campo) or "").strip():
            raise DatosNoValidos(f"Ingrese {nombre}.", campo=campo)
    dni = (datos.get("dni") or "").strip()
    if not (len(dni) == 8 and dni.isdigit()):
        raise DatosNoValidos("El DNI debe tener 8 dígitos.", campo="dni")
    repetido = Usuario.objects.filter(dni=dni)
    if actual is not None:
        repetido = repetido.exclude(pk=actual.pk)
    if repetido.exists():
        raise DatosNoValidos("Ya existe un usuario con ese DNI.", campo="dni")
    rol, sede = datos.get("rol"), datos.get("sede")
    if rol not in Rol.values:
        raise DatosNoValidos("Seleccione un rol.", campo="rol")
    if rol in ROLES_CON_SEDE:  # RN14
        if sede is None:
            raise DatosNoValidos("La sede es obligatoria para Vendedor y Almacenero.", campo="sede")
        if not sede.activo and (actual is None or actual.sede_id != sede.pk):
            raise DatosNoValidos("La sede seleccionada está inactiva.", campo="sede")
        return dni, sede
    if sede is not None:  # Administrador y Compras trabajan con todas las sedes: no llevan sede
        raise DatosNoValidos(f"{Rol(rol).label} no lleva sede porque trabaja con todas. Deje «Sin sede».",
                             campo="sede")
    return dni, None


def _validar_contrasena(contrasena, confirmacion, usuario, campo="contrasena"):
    if contrasena != confirmacion:
        raise DatosNoValidos("Las contraseñas no coinciden.", campo="confirmacion")
    try:
        validate_password(contrasena, user=usuario)   # RNF01: reglas de contraseña segura de Django
    except ValidationError as error:
        raise DatosNoValidos(" ".join(error.messages), campo=campo)


def registrar_usuario(datos, usuario_actual):
    """CUS02: registra al usuario con una contraseña inicial (se guarda cifrada, RNF01)."""
    username = (datos.get("username") or "").strip().lower()
    if not username:
        raise DatosNoValidos("Ingrese el nombre de usuario.", campo="username")
    if not re.fullmatch(r"[a-z0-9.]{3,30}", username):   # uno por persona: inicial del nombre + primer apellido
        raise DatosNoValidos("Use de 3 a 30 letras sin tildes, números o punto, sin espacios. Ej.: asalazar.",
                             campo="username")
    if Usuario.objects.filter(username__iexact=username).exists():
        raise DatosNoValidos("Ese nombre de usuario ya existe.", campo="username")
    dni, sede = _validar_datos_usuario(datos)
    nuevo = Usuario(username=username, first_name=datos["first_name"].strip(), last_name=datos["last_name"].strip(),
                    email=(datos.get("email") or "").strip(), dni=dni, rol=datos["rol"], sede=sede, is_active=True)
    _validar_contrasena(datos.get("contrasena") or "", datos.get("confirmacion") or "", nuevo)
    nuevo.set_password(datos["contrasena"])
    try:
        with transaction.atomic():
            nuevo.save()
    except IntegrityError:
        raise DatosNoValidos("Ese nombre de usuario o DNI ya existe.", campo="username")
    return nuevo


def modificar_usuario(usuario, datos, usuario_actual):
    """El nombre de usuario no se cambia. La contraseña solo cambia si se escribe una nueva."""
    dni, sede = _validar_datos_usuario(datos, actual=usuario)
    if usuario.pk == usuario_actual.pk and datos["rol"] != Rol.ADMINISTRADOR:
        raise DatosNoValidos("No puede quitarse a sí mismo el rol de Administrador.", campo="rol")
    nueva = datos.get("contrasena") or ""
    if nueva:
        _validar_contrasena(nueva, datos.get("confirmacion") or "", usuario)
        usuario.set_password(nueva)
    usuario.first_name = datos["first_name"].strip()
    usuario.last_name = datos["last_name"].strip()
    usuario.email = (datos.get("email") or "").strip()
    usuario.dni, usuario.rol, usuario.sede = dni, datos["rol"], sede
    usuario.save()
    return usuario


def cambiar_estado_usuario(usuario, activo, usuario_actual):
    """Un usuario desactivado ya no puede iniciar sesión (CUS01). Nadie se desactiva a sí mismo."""
    if not activo and usuario.pk == usuario_actual.pk:
        raise ErrorDeNegocio("No puede desactivar su propio usuario.")
    usuario.is_active = activo
    usuario.save(update_fields=["is_active"])
    return usuario
