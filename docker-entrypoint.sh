#!/bin/sh
# Preparar la base de datos y los archivos estáticos, y luego ceder el control al comando principal.
set -e

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec "$@"
