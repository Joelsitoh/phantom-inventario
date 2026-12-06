"""Prueba de desempeño (carga y tensión) contra RNF04: cada pantalla responde en 3 s o menos.

Simula usuarios de los 4 roles que entran al sistema a la vez y abren todas las opciones de su menú
(las mismas de core/permisos.py -> MENU); el Administrador además genera el reporte valorizado de
toda la cadena y lo exporta a PDF y Excel (lo más pesado del sistema). Mide cuánto tarda cada
respuesta completa y la compara con el límite de 3 s.

- Carga: los 14 usuarios de prueba a la vez, 3 vueltas cada uno por todo su menú.
- Tensión: se sube la cantidad de usuarios simultáneos (10, 25, 50, 100) hasta ver dónde se degrada.

Uso, desde sistema/ con el sistema local encendido (runserver) y los datos de cargar_datos_demo:
    .venv\\Scripts\\python docs\\prueba_desempeno.py
    .venv\\Scripts\\python docs\\prueba_desempeno.py --url https://phantom-pe.onrender.com --publico
Con --publico solo se piden páginas que no necesitan sesión (inicio de sesión y una hoja de estilos),
para no usar contraseñas contra el sitio publicado.
"""
import argparse
import os
import re
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

LIMITE = 3.0  # RNF04, segundos

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "phantom.settings")


def cargar_menu_y_usuarios():
    """Lee el menú real y los usuarios de prueba del propio sistema (no se escriben aquí)."""
    import django

    django.setup()
    from django.urls import reverse

    from core.management.commands.cargar_datos_demo import CLAVE_DEMO, USUARIOS
    from core.permisos import MENU

    paginas_por_rol = {}
    for opcion in MENU:
        for rol in opcion.roles:
            paginas_por_rol.setdefault(rol, []).append((opcion.texto, reverse(opcion.url)))
    reporte = urlencode({"tipo": "VALORIZADO", "sede": ""})
    paginas_por_rol["ADMINISTRADOR"] += [
        ("Reporte valorizado (pantalla)", f"{reverse('reportes:reportes')}?{reporte}"),
        ("Reporte valorizado (PDF)", f"{reverse('reportes:exportar')}?{reporte}&formato=PDF"),
        ("Reporte valorizado (Excel)", f"{reverse('reportes:exportar')}?{reporte}&formato=EXCEL"),
    ]
    usuarios = [(u[0], str(u[4])) for u in USUARIOS]
    return paginas_por_rol, usuarios, CLAVE_DEMO


def pedir(opener, url, datos=None, referer=None):
    """Devuelve (código HTTP, segundos, cuerpo). Mide hasta recibir la respuesta completa."""
    cabeceras = {"User-Agent": "prueba-desempeno-phantom"}
    if referer:
        cabeceras["Referer"] = referer
    peticion = Request(url, data=urlencode(datos).encode() if datos else None, headers=cabeceras)
    inicio = time.perf_counter()
    try:
        with opener.open(peticion, timeout=60) as r:
            cuerpo = r.read()
            codigo = r.status
    except HTTPError as e:
        cuerpo, codigo = e.read(), e.code
    except Exception:  # sin respuesta (tiempo agotado, conexión rechazada)
        return 0, time.perf_counter() - inicio, b""
    return codigo, time.perf_counter() - inicio, cuerpo


def usuario_virtual(base, usuario, clave, paginas, vueltas):
    """Un usuario: inicia sesión y recorre su menú `vueltas` veces. Devuelve [(página, código, s)]."""
    opener = build_opener(HTTPCookieProcessor(CookieJar()))
    resultados = []
    url_login = f"{base}/iniciar-sesion/"
    codigo, t, cuerpo = pedir(opener, url_login)
    token = re.search(rb'name="csrfmiddlewaretoken" value="([^"]+)"', cuerpo)
    if not token:
        return [("Iniciar sesión", codigo or 0, t)]
    codigo, t, cuerpo = pedir(opener, url_login, {"csrfmiddlewaretoken": token.group(1).decode(),
                                                  "username": usuario, "password": clave}, url_login)
    entro = codigo == 200 and b"cerrar-sesion" in cuerpo
    resultados.append(("Iniciar sesión", codigo if entro else 0, t))
    if not entro:
        return resultados
    for _ in range(vueltas):
        for texto, ruta in paginas:
            codigo, t, _ = pedir(opener, base + ruta)
            resultados.append((texto, codigo, t))
    return resultados


def resumir(resultados):
    tiempos = sorted(t for _, c, t in resultados if c == 200)
    errores = sum(1 for _, c, _ in resultados if c != 200)
    if not tiempos:
        return {"peticiones": len(resultados), "errores": errores}
    p95 = tiempos[max(0, int(round(0.95 * len(tiempos))) - 1)]
    return {"peticiones": len(resultados), "errores": errores, "promedio": statistics.mean(tiempos),
            "p95": p95, "max": tiempos[-1], "sobre_3s": sum(1 for t in tiempos if t > LIMITE)}


def fila(nombre, r):
    if "promedio" not in r:
        return f"| {nombre} | {r['peticiones']} | {r['errores']} | - | - | - | - | No |"
    cumple = "Sí" if r["max"] <= LIMITE and r["errores"] == 0 else "No"
    return (f"| {nombre} | {r['peticiones']} | {r['errores']} | {r['promedio']:.3f} | {r['p95']:.3f} | "
            f"{r['max']:.3f} | {r['sobre_3s']} | {cumple} |")


CABECERA = ("| {} | Peticiones | Errores | Promedio (s) | P95 (s) | Máximo (s) | > 3 s | Cumple RNF04 |\n"
            "|---|---|---|---|---|---|---|---|")


def ejecutar(base, usuarios, clave, paginas_por_rol, simultaneos, vueltas):
    tareas = [usuarios[i % len(usuarios)] for i in range(simultaneos)]
    with ThreadPoolExecutor(max_workers=simultaneos) as grupo:
        futuros = [grupo.submit(usuario_virtual, base, u, clave, paginas_por_rol[rol], vueltas)
                   for u, rol in tareas]
        return [r for f in futuros for r in f.result()]


def modo_local(base):
    paginas_por_rol, usuarios, clave = cargar_menu_y_usuarios()
    print(f"Sistema: {base}  |  límite RNF04: {LIMITE:.0f} s\n")

    print(f"## Carga: {len(usuarios)} usuarios de los 4 roles a la vez, 3 vueltas por su menú\n")
    inicio = time.perf_counter()
    resultados = ejecutar(base, usuarios, clave, paginas_por_rol, len(usuarios), 3)
    duracion = time.perf_counter() - inicio
    print(CABECERA.format("Pantalla"))
    for nombre in dict.fromkeys(n for n, _, _ in resultados):
        print(fila(nombre, resumir([x for x in resultados if x[0] == nombre])))
    print(fila("**Todas**", resumir(resultados)))
    print(f"\nDuración: {duracion:.1f} s ({len(resultados) / duracion:.1f} peticiones por segundo)\n")

    print("## Tensión: se sube la cantidad de usuarios simultáneos (1 vuelta cada uno)\n")
    print(CABECERA.format("Usuarios a la vez"))
    for simultaneos in (10, 25, 50, 100):
        resultados = ejecutar(base, usuarios, clave, paginas_por_rol, simultaneos, 1)
        navegacion = [x for x in resultados if x[0] != "Iniciar sesión"]
        login = [x for x in resultados if x[0] == "Iniciar sesión"]
        print(fila(f"{simultaneos}: pantallas", resumir(navegacion)))
        print(fila(f"{simultaneos}: iniciar sesión", resumir(login)))


def modo_publico(base):
    print(f"Sistema: {base} (solo páginas sin sesión)  |  límite RNF04: {LIMITE:.0f} s\n")
    opener = build_opener()
    codigo, t, _ = pedir(opener, f"{base}/iniciar-sesion/")
    print(f"Primera visita (si el plan gratuito estaba dormido, incluye el arranque): {t:.2f} s, código {codigo}\n")
    print(CABECERA.format("Visitantes a la vez"))
    for simultaneos in (1, 5, 10, 25, 50):
        def visitante(_):
            o = build_opener()
            return [("login", *pedir(o, f"{base}/iniciar-sesion/")[:2]),
                    ("css", *pedir(o, f"{base}/static/css/phantom.css")[:2])]
        with ThreadPoolExecutor(max_workers=simultaneos) as grupo:
            resultados = [r for lista in grupo.map(visitante, range(simultaneos * 3)) for r in lista]
        print(fila(str(simultaneos), resumir(resultados)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--publico", action="store_true", help="solo páginas sin sesión")
    args = parser.parse_args()
    (modo_publico if args.publico else modo_local)(args.url.rstrip("/"))
