#!/usr/bin/env bash
# Construcción en Render (E12). Render ejecuta este archivo en cada despliegue.
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput

# Datos de prueba (sedes, usuarios de cada rol, productos y stock inicial). No duplica nada.
if [ "${CARGAR_DATOS_DEMO:-0}" = "1" ]; then
  python manage.py cargar_datos_demo
fi
