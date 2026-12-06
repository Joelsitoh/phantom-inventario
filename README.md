# PHANTOM - Sistema de Gestión de Inventario

Aplicación web para la cadena de tiendas Phantom (videojuegos, consolas, accesorios y coleccionables), con stock por sede y 4 roles: Administrador, Vendedor, Almacenero y Encargado de Compras.

Tecnología: **Python 3.13 + Django 5.2**, **PostgreSQL**, plantillas de Django + **Bootstrap 5**. El diseño completo está en `../PLAN_SISTEMA.md`.

## 1. Qué instalar (una vez por computadora)

1. **Python 3.13** - https://www.python.org/downloads/ (marcar «Add python.exe to PATH»).
2. **Git** - https://git-scm.com/download/win
3. **PostgreSQL 17** - https://www.postgresql.org/download/windows/ (instalador EDB). Dejar el puerto **5432** y **anotar la contraseña** del usuario `postgres`. Marcar *pgAdmin 4* y *Command Line Tools*.
4. **VS Code** (recomendado).

## 2. Preparar el proyecto

Todos los comandos se escriben en una terminal abierta **dentro de la carpeta `sistema/`**.

1. Crear el entorno virtual e instalar las librerías:
   ```bash
   py -3.13 -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```
2. Crear la base de datos vacía `phantom` (pide la contraseña de `postgres`):
   ```bash
   "C:\Program Files\PostgreSQL\17\bin\createdb.exe" -U postgres phantom
   ```
   (También se puede crear desde pgAdmin: clic derecho en *Databases* → *Create* → *Database…* → nombre `phantom`.)
3. Copiar `.env.example` como `.env` y completar:
   - `SECRET_KEY`: generar una con
     ```bash
     .venv\Scripts\python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
     ```
   - `DATABASE_URL`: cambiar `CONTRASENA_DE_POSTGRES` por la contraseña real. Si la contraseña tiene símbolos como `@`, `:` o `/`, hay que escribirlos codificados (`@` = `%40`, `:` = `%3A`, `/` = `%2F`).
4. Crear las tablas y cargar los datos de prueba:
   ```bash
   .venv\Scripts\python manage.py migrate
   .venv\Scripts\python manage.py cargar_datos_demo
   ```

## 3. Ejecutar

```bash
.venv\Scripts\python manage.py runserver
```
Abrir http://127.0.0.1:8000/ en el navegador. Para detenerlo: `Ctrl + C`.

## 4. Usuarios de prueba

Todos tienen la contraseña **`Phantom.2026`** (solo para pruebas; se crean con `cargar_datos_demo`).

| Usuario | Persona | Rol | Sede |
|---|---|---|---|
| `jmarinas` | Joel Mariñas Rios | Administrador | Todas |
| `xamador` | Xiomara Amador Contreras | Administrador | Todas |
| `jroque` | Jean Roque Saavedra | Administrador | Todas |
| `cmendoza` | Carlos Mendoza Paz | Encargado de Compras | Todas |
| `vrios` | Valeria Ríos Castro | Vendedor | Phantom Trujillo |
| `lvega` | Luis Vega Torres | Almacenero | Phantom Trujillo |
| `mchavez` | María Chávez León | Vendedor | Phantom Chiclayo |
| `jquispe` | Jorge Quispe Rojas | Almacenero | Phantom Chiclayo |
| `sramos` | Sofía Ramos Díaz | Vendedor | Phantom Piura |
| `dflores` | Diego Flores Silva | Almacenero | Phantom Piura |
| `rparedes` | Renzo Paredes Huamán | Vendedor | Phantom Jockey Plaza (Lima) |
| `lcampos` | Lucía Campos Arce | Almacenero | Phantom Jockey Plaza (Lima) |
| `ktorres` | Kevin Torres Salas | Vendedor | Phantom Plaza Norte (Lima) |
| `gnunez` | Gabriela Núñez Ortiz | Almacenero | Phantom Plaza Norte (Lima) |

Los administradores son los 3 integrantes del equipo. El nombre de usuario no lleva tildes ni «ñ» (como un correo: Mariñas → `jmarinas`); el nombre completo sí las lleva.

Cada persona tiene su propio usuario (inicial del nombre + primer apellido, sin tildes) para que el sistema sepa quién hizo cada venta o movimiento. Si se repite, se agrega la inicial del segundo apellido. Al iniciar sesión no importan las mayúsculas del usuario; la contraseña sí debe ser exacta. Lima tiene dos tiendas: cada tienda es una sede con su propio almacén.

**Panel técnico `/admin`** (no forma parte del sistema; solo para soporte): crear un superusuario con
```bash
.venv\Scripts\python manage.py createsuperuser
```

## 5. Pruebas automáticas

```bash
.venv\Scripts\python manage.py test
```
Las pruebas crean una base temporal (`test_phantom`) y la borran al terminar; no tocan los datos.

## 6. Cómo está organizado el código

| Carpeta | Qué contiene |
|---|---|
| `phantom/` | Configuración (`settings.py`, `urls.py`) |
| `core/` | Sede, Usuario, inicio de sesión, permisos por rol (`permisos.py`), menú, pantalla principal |
| `catalogo/` | Categoría, Producto |
| `inventario/` | Stock por sede, movimientos, transferencias, ajustes, alertas |
| `ventas/` | Cliente, comprobante de venta |
| `compras/` | Proveedor, solicitud de reposición, orden de compra, nota de recepción |
| `reportes/` | Reportes y exportación (sin tablas propias) |
| `templates/` | Pantallas (`base.html`, `menu.html`, una carpeta por app) |
| `static/` | Estilos (`css/phantom.css`) y logo |

Capas (RNF10): **plantilla** (`i_…` del informe) → **vista** (`views.py`, sin reglas del negocio) → **servicio** (`services.py`, una función por control `c_…`) → **modelo** (`models.py`, entidades `e_…`). El stock solo se modifica en `inventario/services.py → actualizar_stock()`.

## 7. Subir a GitHub (lo hace un integrante, una sola vez)

1. En https://github.com/new crear un repositorio **privado** llamado `phantom-inventario`, **sin** README ni .gitignore (ya existen aquí).
2. En la carpeta `sistema/`:
   ```bash
   git remote add origin https://github.com/USUARIO/phantom-inventario.git
   git push -u origin main
   ```
3. Invitar a los otros integrantes en *Settings → Collaborators*.

El archivo `.env` y la carpeta `.venv/` **no se suben** (están en `.gitignore`): cada integrante crea los suyos con los pasos 1 y 2.

## 8. Documentos de apoyo para el informe

| Archivo | Para qué sirve |
|---|---|
| `docs/pruebas.md` | Las pruebas por tipo (caja negra, valores límite, negativas, reglas de negocio, seguridad…) y el recorrido manual. |
| `docs/requisitos_no_funcionales.md` | Cada RNF con cómo se cumple y la prueba que lo demuestra (defensa). |
| `docs/mapa_navegacion.md` | Mapa de pantallas por rol (sección 3.4 Interfaces). |
| `docs/esquema.sql` | `CREATE TABLE` real de las 17 tablas (sección 3.6). Se regenera con `docs/generar_esquema.py` después de una migración. |
| `docs/consultas_ejemplo.sql` | Tres INSERT de prueba, la consulta de stock por sede, las reglas de integridad y la prueba de la doble venta del último producto (3.6). |
| `docs/despliegue.md` | Nodos, versiones, variables de entorno y cómo se publica (4.2 Diagrama de despliegue). |
| `docs/prueba_desempeno.py` | Prueba de carga y tensión contra RNF04 (resultados en `docs/pruebas.md` sección 7). |
| `docs/diseno/` | Referencias del rediseño visual (logo y patrón a evitar). |

## 9. Sistema publicado en internet (E12)

- **Enlace:** https://phantom-pe.onrender.com (los mismos usuarios de la sección 4).
- **Aplicación:** Render, plan gratuito (servicio `phantom-pe`, creado a mano el 18/11/2026 con la misma configuración que `render.yaml`. Cada `git push` a `main` vuelve a publicar solo.
- **Base de datos:** Neon, PostgreSQL, región AWS US East 2 (Ohio), conexión directa (sin «pooling»).
- **Claves:** `SECRET_KEY` la genera Render; `DATABASE_URL` se pegó a mano en Render (Environment). Ninguna está en el código.
- **Ojo, plan gratuito:** si nadie entra en unos 15 minutos el sitio «se duerme» y la primera visita tarda cerca de 1 minuto. Antes de exponer, abrirlo con anticipación.
- Para cambiar la contraseña de la base: Neon → *Roles* → `neondb_owner` → *Reset password*; copiar la nueva dirección (Connect, sin pooling) y pegarla en Render → servicio `phantom-pe` → *Environment* → `DATABASE_URL` → *Save*.
