"""Pantallas genéricas de mantenimiento: listado con buscador, formulario y Activar/Desactivar.

Las usan Usuarios (CUS02), Sedes (CUS03), Categorías (CUS04), Proveedores (CUS09) y
Productos (CUS05–CUS08), así no se repite el mismo código cinco veces (PLAN_SISTEMA 8).

Esto es capa de VISTA: recibe la petición, llama al servicio de cada app y muestra la
pantalla. Las reglas del negocio están en los services.py; aquí no hay ninguna.
Nada se elimina: solo se desactiva (PLAN_SISTEMA 1.1, punto 6).
"""

from dataclasses import dataclass, field
from typing import Callable

from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from .errores import ErrorDeNegocio

POR_PAGINA = 25
ESTADOS = [("todos", "Todos"), ("activos", "Activos"), ("inactivos", "Inactivos")]


@dataclass
class Columna:
    titulo: str
    valor: Callable          # función objeto -> texto
    clase: str = ""          # «num», «codigo», «principal»...


@dataclass
class Mantenimiento:
    titulo: str              # «Categorías»
    singular: str            # «categoría»
    femenino: bool           # para los mensajes: «registrada» / «registrado»
    caso: str                # «CUS04»
    descripcion: str
    urls: dict               # lista, nuevo, modificar, estado (nombres de URL)
    formulario_registro: type
    formulario_modificacion: type
    columnas: list
    listar: Callable         # (texto, estado) -> consulta
    registrar: Callable      # (datos, usuario) -> objeto
    modificar: Callable      # (objeto, datos, usuario) -> objeto
    cambiar_estado: Callable  # (objeto, activo, usuario) -> objeto
    titulo_registro: str = ""
    titulo_modificacion: str = ""
    secciones: list = field(default_factory=list)   # [(título, [campos])]; vacío = todos juntos
    texto_busqueda: str = "Buscar"
    esta_activo: Callable = lambda objeto: objeto.activo

    def participio(self, masculino):
        return masculino[:-1] + "a" if self.femenino else masculino


def vista_lista(request, m):
    texto = request.GET.get("q", "").strip()
    estado = request.GET.get("estado", "todos")
    if estado not in dict(ESTADOS):
        estado = "todos"
    pagina = Paginator(m.listar(texto, estado), POR_PAGINA).get_page(request.GET.get("pagina"))
    filas = [{
        "objeto": objeto,
        "celdas": [(c.valor(objeto), c.clase) for c in m.columnas],
        "activo": m.esta_activo(objeto),
        "url_modificar": reverse(m.urls["modificar"], args=[objeto.pk]),
        "url_estado": reverse(m.urls["estado"], args=[objeto.pk]),
    } for objeto in pagina]
    return render(request, "mantenimiento/lista.html", {
        "m": m, "filas": filas, "pagina": pagina, "texto": texto, "estado": estado, "estados": ESTADOS,
        "hay_filtros": bool(texto) or estado != "todos", "url_nuevo": reverse(m.urls["nuevo"]),
        "volver": request.get_full_path(),
    })


def vista_formulario(request, m, objeto=None):
    clase = m.formulario_modificacion if objeto else m.formulario_registro
    formulario = clase(request.POST or None, instance=objeto)
    if request.method == "POST" and formulario.is_valid():
        if objeto and not formulario.has_changed():
            # Pulsó «Guardar» sin cambiar nada: no se dice «modificado» porque no se modificó nada.
            articulo = "la" if m.femenino else "el"
            messages.info(request, f"No se hizo ningún cambio en {articulo} {m.singular} «{objeto}».")
            return redirect(m.urls["lista"])
        try:
            if objeto:
                resultado = m.modificar(objeto, formulario.cleaned_data, request.user)
            else:
                resultado = m.registrar(formulario.cleaned_data, request.user)
        except ErrorDeNegocio as error:
            formulario.add_error(error.campo if error.campo in formulario.fields else None, error.mensaje)
        else:
            accion = m.participio("modificado") if objeto else m.participio("registrado")
            messages.success(request, f"{m.singular.capitalize()} «{resultado}» {accion} correctamente.")
            return redirect(m.urls["lista"])
    return render(request, "mantenimiento/formulario.html", {
        "m": m, "formulario": formulario, "objeto": objeto,
        "titulo": m.titulo_modificacion if objeto else m.titulo_registro,
        "secciones": _secciones(m, formulario), "url_lista": reverse(m.urls["lista"]),
    })


def vista_cambiar_estado(request, m, objeto):
    """Solo por POST (botón Activar/Desactivar del listado). Nunca elimina."""
    activar = not m.esta_activo(objeto)
    try:
        m.cambiar_estado(objeto, activar, request.user)
    except ErrorDeNegocio as error:
        messages.error(request, error.mensaje)
    else:
        accion = m.participio("activado") if activar else m.participio("desactivado")
        messages.success(request, f"{m.singular.capitalize()} «{objeto}» {accion}.")
    volver = request.POST.get("volver", "")
    if url_has_allowed_host_and_scheme(volver, allowed_hosts={request.get_host()}):
        return redirect(volver)
    return redirect(m.urls["lista"])


def _secciones(m, formulario):
    if not m.secciones:
        return [("", [formulario[nombre] for nombre in formulario.fields])]
    usados, resultado = set(), []
    for titulo, nombres in m.secciones:
        campos = [formulario[n] for n in nombres if n in formulario.fields]
        usados.update(nombres)
        if campos:
            resultado.append((titulo, campos))
    sobrantes = [formulario[n] for n in formulario.fields if n not in usados]
    if sobrantes:
        resultado.append(("Otros datos", sobrantes))
    return resultado
