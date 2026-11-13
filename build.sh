#!/usr/bin/env bash
# Construcción en Render (E12). Render ejecuta este archivo en cada despliegue.
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
