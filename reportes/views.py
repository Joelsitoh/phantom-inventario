"""Vistas de reportes: CUS24 Generar reporte de inventario (i_Reportes) y CUS25 Exportar reporte."""

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render

from core.errores import ErrorDeNegocio
from core.permisos import ADMIN, rol_requerido

from . import services
from .forms import FormularioReporte


@rol_requerido(ADMIN)
def reportes(request):
    """CUS24: el administrador elige tipo y sede, pulsa «Generar» y ve la tabla con totales (alterno 4.1 si está vacío)."""
    formulario = FormularioReporte(request.GET if "tipo" in request.GET else None)
    reporte = None
    if formulario.is_bound and formulario.is_valid():
        reporte = services.generar_reporte(formulario.cleaned_data["tipo"], formulario.cleaned_data["sede"])
    return render(request, "reportes/reportes.html", {"formulario": formulario, "reporte": reporte})


@rol_requerido(ADMIN)
def exportar(request):
    """CUS25 (alterno 4.2 de CUS24): descarga el mismo reporte en PDF o Excel."""
    formulario = FormularioReporte(request.GET)
    if not formulario.is_valid():
        messages.error(request, "Primero genere un reporte válido.")
        return redirect("reportes:reportes")
    try:
        reporte = services.generar_reporte(formulario.cleaned_data["tipo"], formulario.cleaned_data["sede"])
        contenido, tipo_archivo, nombre = services.exportar_reporte(reporte, request.GET.get("formato", "").upper())
    except ErrorDeNegocio as error:
        messages.error(request, error.mensaje)
        return redirect("reportes:reportes")
    respuesta = HttpResponse(contenido, content_type=tipo_archivo)
    respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
    return respuesta
