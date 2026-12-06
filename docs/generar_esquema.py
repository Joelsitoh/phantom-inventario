"""Genera docs/esquema.sql a partir de la base de datos real (PLAN_SISTEMA 12.71, informe 3.6).

No se escribe nada a mano: se ejecuta pg_dump --schema-only sobre las 17 tablas propias del
sistema (sin las tablas internas de Django) y solo se ordena su salida por tabla, para que cada
CREATE TABLE quede junto a sus claves (PK, UNIQUE, FK) e índices. No se cambia ninguna definición.

Uso, desde la carpeta sistema/ (lee DATABASE_URL del archivo .env):
    .venv\\Scripts\\python docs\\generar_esquema.py
"""
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path

from dotenv import dotenv_values

CARPETA = Path(__file__).resolve().parent
SISTEMA = CARPETA.parent

# Orden de lectura: primero las tablas a las que otras apuntan (así el archivo se puede ejecutar
# de arriba abajo en una base vacía). Agrupadas por área, como en el diagrama de clases.
TABLAS = [
    ("Acceso", ["core_sede", "core_usuario"]),
    ("Catálogo", ["catalogo_categoria", "catalogo_producto"]),
    ("Inventario", ["inventario_productosede", "inventario_movimientoinventario",
                    "inventario_transferencia", "inventario_detalletransferencia"]),
    ("Ventas", ["ventas_cliente", "ventas_comprobanteventa", "ventas_detallecomprobante"]),
    ("Compras", ["compras_proveedor", "compras_ordencompra", "compras_detalleordencompra",
                 "compras_solicitudreposicion", "compras_notarecepcion",
                 "compras_detallenotarecepcion"]),
]
ORDEN_TIPO = {"TABLE": 0, "SEQUENCE": 1, "CONSTRAINT": 2, "FK CONSTRAINT": 3, "INDEX": 4}


def buscar_pg_dump():
    encontrado = shutil.which("pg_dump")
    if encontrado:
        return encontrado
    for version in ("17", "16"):
        ruta = Path(rf"C:\Program Files\PostgreSQL\{version}\bin\pg_dump.exe")
        if ruta.exists():
            return str(ruta)
    raise SystemExit("No se encontró pg_dump (instale PostgreSQL o agréguelo al PATH).")


def main():
    url = dotenv_values(SISTEMA / ".env")["DATABASE_URL"]
    todas = [t for _, grupo in TABLAS for t in grupo]
    args = [buscar_pg_dump(), "--schema-only", "--no-owner", "--no-privileges", "--no-comments",
            "--dbname", url]
    for tabla in todas:
        args += ["-t", f"public.{tabla}"]
    salida = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", check=True).stdout
    version = re.search(r"Dumped from database version (\S+)", salida).group(1)

    # pg_dump separa cada objeto con un encabezado «-- Name: …; Type: …»; se agrupan por tabla.
    bloques = {t: [] for t in todas}
    partes = re.split(r"^--\n-- Name: (.+?); Type: (.+?); Schema: .*\n--\n", salida, flags=re.M)
    for i in range(1, len(partes), 3):
        nombre, tipo, sql = partes[i], partes[i + 1], partes[i + 2]
        sql = re.split(r"^--\n-- PostgreSQL database dump complete|^\\unrestrict", sql, flags=re.M)[0].strip()
        if tipo == "INDEX":
            tabla = re.search(r" ON public\.(\w+) ", sql).group(1)
        else:
            tabla = nombre.split()[0]
            if tipo == "SEQUENCE":
                tabla = re.search(r"ALTER TABLE public\.(\w+) ", sql).group(1)
                sql = sql.split(" (\n")[0] + ";"   # la columna id se numera sola (IDENTITY)
        bloques[tabla].append((ORDEN_TIPO[tipo], nombre, sql.replace("public.", "")))

    lineas = [
        "-- Esquema de la base de datos del sistema PHANTOM (informe 3.6).",
        f"-- Sacado de la base real con pg_dump --schema-only (PostgreSQL {version}), {date.today():%d/%m/%Y}.",
        "-- Solo las 17 tablas propias: 12 clases del dominio + ProductoSede (relación Producto-Sede con su",
        "-- stock) + 4 detalles. No incluye las tablas internas de Django (sesiones, permisos, migraciones).",
        "-- La base publicada en Neon se crea con las mismas migraciones, así que tiene este mismo esquema.",
        "-- Se puede ejecutar de arriba abajo en una base vacía. Regenerar con docs/generar_esquema.py.",
        "--",
        "-- Cómo leerlo: cada CREATE TABLE trae sus CHECK; debajo van su PRIMARY KEY, sus UNIQUE, sus",
        "-- FOREIGN KEY (REFERENCES) y sus índices. Las FOREIGN KEY no dicen ON DELETE porque Django 5.2",
        "-- aplica esa regla en el código: PROTECT en todas (no se borra nada que tenga historia) y CASCADE",
        "-- solo del documento a su detalle (composición). En la base, borrar una fila referida da error.",
        "",
    ]
    for area, grupo in TABLAS:
        lineas += ["", f"-- {'=' * 70}", f"-- {area}", f"-- {'=' * 70}"]
        for tabla in grupo:
            lineas += ["", f"-- Tabla {tabla}"]
            for _, _, sql in sorted(bloques[tabla], key=lambda b: (b[0], b[1])):
                lineas.append(sql)
    (CARPETA / "esquema.sql").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"docs/esquema.sql: {len(todas)} tablas, PostgreSQL {version}")


if __name__ == "__main__":
    main()
