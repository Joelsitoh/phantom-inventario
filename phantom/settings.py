"""
Configuración del sistema PHANTOM (Django 5.2).

Los datos sensibles (clave secreta, base de datos) se leen del archivo `.env`
que NO se sube a GitHub. Ver `.env.example` y `README.md`.
"""

import os
import warnings
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _variable(nombre, por_defecto=None):
    valor = os.environ.get(nombre, por_defecto)
    if valor is None:
        raise ImproperlyConfigured(
            f"Falta la variable {nombre} en el archivo .env (copie .env.example como .env)."
        )
    return valor


SECRET_KEY = _variable("SECRET_KEY")
DEBUG = _variable("DEBUG", "False").lower() in ("true", "1", "si", "sí")
ALLOWED_HOSTS = [h.strip() for h in _variable("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]

# Render (despliegue, RNF07) da el nombre público del sitio en esta variable: se acepta solo.
_HOST_RENDER = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
if _HOST_RENDER:
    ALLOWED_HOSTS.append(_HOST_RENDER)
    CSRF_TRUSTED_ORIGINS.append(f"https://{_HOST_RENDER}")


# --- Aplicaciones (las 6 apps propias son los componentes del diagrama 4.1) ---
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",   # búsqueda sin importar tildes (unaccent)
    "core",
    "catalogo",
    "inventario",
    "ventas",
    "compras",
    "reportes",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # RNF02: toda página exige sesión, salvo el inicio de sesión.
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "phantom.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.menu",
            ],
        },
    },
]

WSGI_APPLICATION = "phantom.wsgi.application"


# --- Base de datos: PostgreSQL (RNF11). La dirección viene de DATABASE_URL ---
# Conexión reutilizable 10 min solo con Gunicorn (DEBUG=False: procesos fijos). En local, runserver
# atiende cada petición en un hilo nuevo y las conexiones guardadas se acumulaban hasta agotar las
# 100 que acepta PostgreSQL (defecto hallado en la prueba de tensión del 05/12/2026, docs/pruebas.md).
DATABASES = {
    "default": dj_database_url.parse(_variable("DATABASE_URL"), conn_max_age=0 if DEBUG else 600),
}
if DATABASES["default"]["ENGINE"].endswith("postgresql"):
    # Si PostgreSQL no está encendido, avisar a los 5 segundos en vez de quedarse esperando.
    DATABASES["default"].setdefault("OPTIONS", {})["connect_timeout"] = 5


# --- Usuarios y contraseñas ---
# Debe estar puesto ANTES de la primera migración.
AUTH_USER_MODEL = "core.Usuario"
AUTHENTICATION_BACKENDS = ["core.backends.BackendUsuarioSinMayusculas"]

# RNF01: contraseñas cifradas con el algoritmo por defecto de Django (PBKDF2).
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "core:iniciar_sesion"
LOGIN_REDIRECT_URL = "core:principal"
LOGOUT_REDIRECT_URL = "core:iniciar_sesion"

# RNF02: la sesión se cierra tras 30 minutos sin actividad.
SESSION_COOKIE_AGE = 1800  # segundos
SESSION_SAVE_EVERY_REQUEST = True  # cada petición reinicia el contador


# --- Idioma y hora (RNF05) ---
LANGUAGE_CODE = "es-pe"
TIME_ZONE = "America/Lima"
USE_I18N = True
USE_TZ = True


# --- Archivos estáticos (WhiteNoise los sirve también en el servidor) ---
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
# En desarrollo la carpeta staticfiles/ no existe (se crea con collectstatic al desplegar): no avisar.
warnings.filterwarnings("ignore", message="No directory at")
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Los mensajes de error de Django se muestran en rojo con Bootstrap.
from django.contrib.messages import constants as mensajes  # noqa: E402

MESSAGE_TAGS = {mensajes.ERROR: "danger"}

if not DEBUG:
    # En internet todo va por HTTPS: las cookies de sesión solo viajan cifradas.
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "True") == "True"
    CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
    if _HOST_RENDER:
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")   # Render atiende el HTTPS por delante
        SECURE_SSL_REDIRECT = True
        SECURE_HSTS_SECONDS = 3600
        SECURE_CONTENT_TYPE_NOSNIFF = True
