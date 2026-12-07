# Despliegue del sistema PHANTOM (datos reales para el diagrama 4.2)

Revisado el 05/12/2026. Aquí solo está lo que existe: dos servicios en internet (Render para la aplicación y Neon para la base de datos), el repositorio en GitHub y la versión local para exponer. **No hay** servidores propios, balanceador, firewall propio, servidor de respaldo ni tablets.

- **Enlace:** https://phantom-pe.onrender.com
- **Repositorio:** https://github.com/Joelsitoh/phantom-inventario (público, se puede ver sin cuenta)

## 1. Nodos

| Nodo (estereotipo en el diagrama) | Qué es | Características técnicas | De dónde sale el dato |
|---|---|---|---|
| «pc client» Navegador (1..*) | Cualquier PC, laptop o celular de una sede con un navegador actual. No se instala nada. | Chrome, Edge o Firefox actuales; HTML + CSS (Bootstrap 5 servido por el propio sistema); funciona sin JavaScript. Uno o más por sede (5 sedes en los datos demo: Trujillo, Chiclayo, Piura, Jockey Plaza y Plaza Norte). | `docs/pruebas.md` sección 6 |
| «pc server» Render, servicio web `phantom-pe` | Servidor de aplicaciones en la nube (Render). Contiene la aplicación Django. | Plan **gratuito** (Free): 0.1 CPU y 512 MB de RAM. Región **Ohio (EE. UU.)**. Python **3.13.4**. Servidor **Gunicorn** con **2 procesos** (`WEB_CONCURRENCY=2`). Se «duerme» tras 15 minutos sin visitas y la primera visita tarda cerca de 1 minuto. Sin disco propio: todo lo que se guarda va a la base de datos. | `render.yaml`; Render, página de precios y https://render.com/docs/free (05/12/2026) |
| «database server» Neon PostgreSQL | Base de datos administrada en la nube (Neon). | PostgreSQL; región **AWS US East 2 (Ohio)**; plan **gratuito**: 1 GB de almacenamiento por proyecto, cómputo que se apaga a los 5 minutos sin uso (scale to zero) y 100 horas-CU al mes. Conexión **directa** (sin «pooling»), cifrada con SSL. **Versión exacta de PostgreSQL: por confirmar** en la consola de Neon (no se pudo leer sin iniciar sesión; ver sección 7). | `sistema/README.md` sección 9; Neon, página de precios (05/12/2026) |
| «storage»/artefacto: Repositorio GitHub | Código fuente (`sistema/`). Render lo descarga y despliega solo. | Git; rama `main`; repositorio público. | `sistema/README.md` |

**Rutas de comunicación (asociaciones):**

| De → A | Protocolo | Multiplicidad |
|---|---|---|
| Navegador → Render | **HTTPS** (puerto 443, TLS 1.3, certificado automático de Render emitido por Google Trust Services). Si se entra por `http://`, responde 301 y lleva a `https://`. | 1..* navegadores a 1 servicio |
| Render → Neon | **TCP/IP con SSL** (protocolo de PostgreSQL, puerto 5432) usando `DATABASE_URL`. Cada proceso de Gunicorn reutiliza su conexión hasta 10 minutos (`conn_max_age=600`). | 1 servicio a 1 base |
| GitHub → Render | HTTPS. Cada `git push` a `main` dispara una construcción y publicación nueva. | 1 a 1 |

## 2. Qué va instalado en cada nodo (artefactos)

**En Render** (artefacto «executable»: el proyecto Django `phantom`, que Gunicorn ejecuta con `phantom.wsgi:application`):
- Las 6 apps (componentes del diagrama 4.1): `core`, `catalogo`, `inventario`, `ventas`, `compras`, `reportes`.
- Las plantillas HTML (`templates/`) y los archivos estáticos ya preparados (`staticfiles/`: CSS, Bootstrap, íconos, fuentes, logo), que los entrega **WhiteNoise** desde la misma aplicación, comprimidos.
- Librerías («library», `requirements.txt`): Django 5.2, psycopg 3 (conector de PostgreSQL), dj-database-url, python-dotenv, WhiteNoise, Gunicorn, openpyxl (Excel) y xhtml2pdf (PDF).

**En Neon:** la base de datos con las **17 tablas** del sistema (esquema en `docs/esquema.sql`) más las tablas internas de Django (sesiones, permisos, migraciones). Las sesiones de los usuarios se guardan en la tabla de sesiones, por eso no importa a cuál de los 2 procesos llegue cada clic.

**En el navegador:** nada instalado; recibe páginas HTML y la cookie de sesión (solo viaja por HTTPS).

## 3. Cómo se publica (desde GitHub)

1. Un integrante sube los cambios: `git push` a la rama `main` del repositorio.
2. Render lo detecta y ejecuta `build.sh`:
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   python manage.py collectstatic --noinput   # prepara los estilos e imágenes
   python manage.py migrate --noinput         # crea o actualiza las tablas en Neon
   python manage.py cargar_datos_demo         # solo si CARGAR_DATOS_DEMO=1; no duplica nada
   ```
3. Si todo salió bien, arranca el servicio con el **comando de inicio** `gunicorn phantom.wsgi:application` (2 procesos) y reemplaza a la versión anterior. Si la construcción falla, sigue funcionando la versión anterior.
4. Render revisa que el sitio esté vivo pidiendo `/iniciar-sesion/` (`healthCheckPath`).

La configuración está escrita en `render.yaml` (Blueprint). El servicio actual `phantom-pe` se creó a mano el 18/11/2026 con esa misma configuración (Render no deja cambiar la dirección de un servicio; el primero era `phantom-0408`).

## 4. Variables de entorno (solo los nombres; los valores no están en el código)

| Variable | Para qué | Quién la pone |
|---|---|---|
| `PYTHON_VERSION` | Versión de Python en Render (3.13.4) | `render.yaml` |
| `SECRET_KEY` | Clave secreta de Django (firma las sesiones) | Render la genera sola; nadie la ve |
| `DEBUG` | `False` en internet (no muestra detalles de errores) | `render.yaml` |
| `DATABASE_URL` | Dirección de la base de Neon, con usuario y contraseña | Se pegó a mano en Render (Environment) |
| `WEB_CONCURRENCY` | Cantidad de procesos de Gunicorn (2) | `render.yaml` |
| `CARGAR_DATOS_DEMO` | `1` = cargar sedes, usuarios y productos de prueba al publicar | `render.yaml` |
| `RENDER_EXTERNAL_HOSTNAME` | Nombre público del sitio; el sistema lo acepta solo y activa HTTPS obligatorio | Render, automática |
| `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `SESSION_COOKIE_SECURE` | Opcionales (en Render no hacen falta) | - |

En la versión local estas variables van en `sistema/.env` (no se sube a GitHub; hay un `.env.example` sin valores reales).

## 5. Seguridad del despliegue

- **HTTPS obligatorio**: redirección 301 de `http` a `https`, encabezado HSTS (`max-age=3600`), cookies de sesión y CSRF marcadas `Secure`, `nosniff`. Comprobado el 05/12/2026 con `curl -I`.
- Las claves (`SECRET_KEY`, `DATABASE_URL`) solo están en Render; el repositorio no tiene ninguna.
- La base de Neon solo acepta conexiones cifradas (SSL) con usuario y contraseña.

## 6. Versión local (para exponer sin internet)

| Elemento | Valor |
|---|---|
| Equipo | La laptop de un integrante (la de Joel: Windows 11) |
| Python | 3.13 (en la PC de Joel: 3.13.14) con entorno virtual `sistema/.venv` |
| Base de datos | PostgreSQL **17** local (en la PC de Joel: 17.12), base `phantom`, puerto 5432 |
| Servidor | `python manage.py runserver` → http://127.0.0.1:8000/ (servidor de desarrollo de Django, un proceso) |
| Datos | `python manage.py migrate` y `python manage.py cargar_datos_demo` (mismos usuarios que el sitio publicado) |

Pasos completos en `sistema/README.md` secciones 1 a 3. Funciona sin internet porque Bootstrap, íconos y fuentes están dentro de `static/`.

## 7. Datos por confirmar (no inventados)

- **Versión de PostgreSQL en Neon:** entrar a https://console.neon.tech → proyecto del sistema → *SQL Editor* → `SELECT version();`, o ver *Settings* del proyecto. Anotarla aquí y en el diagrama 4.2. Las migraciones se probaron en PostgreSQL 17 local.
- Las versiones exactas de las librerías en Render pueden ser algo más nuevas que en local, porque `requirements.txt` fija rangos (por ejemplo `Django>=5.2,<5.3`). En la PC de Joel: Django 5.2.19, psycopg 3.3.9, Gunicorn 27.0.1, WhiteNoise 6.12.0. El registro de cada construcción en Render (*Events → Deploy*) muestra las que instaló.
