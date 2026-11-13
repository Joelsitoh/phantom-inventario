"""Servicios de compras (capa de control). Por ahora CUS09 Gestionar proveedores; el resto en E7 y E8."""

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import Q

from core.errores import DatosNoValidos
from core.services import filtrar_por_estado

from .models import Proveedor


def listar_proveedores(texto="", estado="todos"):
    proveedores = Proveedor.objects.all()
    if texto:
        proveedores = proveedores.filter(Q(ruc__icontains=texto) | Q(razon_social__icontains=texto)
                                         | Q(contacto__icontains=texto))
    return filtrar_por_estado(proveedores, estado)


def _datos_limpios(datos):
    razon = (datos.get("razon_social") or "").strip()
    if not razon:
        raise DatosNoValidos("Ingrese la razón social.", campo="razon_social")
    correo = (datos.get("correo") or "").strip()
    if correo:
        try:
            validate_email(correo)
        except ValidationError:
            raise DatosNoValidos("Ingrese un correo válido.", campo="correo")
    telefono = (datos.get("telefono") or "").strip()
    if telefono and not all(c.isdigit() or c in " +-()" for c in telefono):
        raise DatosNoValidos("El teléfono solo puede tener números y los signos + - ( ).", campo="telefono")
    return {"razon_social": razon, "direccion": (datos.get("direccion") or "").strip(), "telefono": telefono,
            "correo": correo, "contacto": (datos.get("contacto") or "").strip()}


def registrar_proveedor(datos, usuario):
    ruc = (datos.get("ruc") or "").strip()
    if not (len(ruc) == 11 and ruc.isdigit()):
        raise DatosNoValidos("El RUC debe tener 11 dígitos.", campo="ruc")
    limpios = _datos_limpios(datos)
    if Proveedor.objects.filter(ruc=ruc).exists():
        raise DatosNoValidos("Ya existe un proveedor con ese RUC.", campo="ruc")
    try:
        with transaction.atomic():
            return Proveedor.objects.create(ruc=ruc, activo=True, **limpios)
    except IntegrityError:
        raise DatosNoValidos("Ya existe un proveedor con ese RUC.", campo="ruc")


def modificar_proveedor(proveedor, datos, usuario):
    """El RUC no se cambia (identifica al proveedor en sus órdenes de compra)."""
    for campo, valor in _datos_limpios(datos).items():
        setattr(proveedor, campo, valor)
    proveedor.save()
    return proveedor


def cambiar_estado_proveedor(proveedor, activo, usuario):
    """Un proveedor inactivo no aparece al generar órdenes de compra (CUS16); sus órdenes quedan."""
    proveedor.activo = activo
    proveedor.save(update_fields=["activo"])
    return proveedor
