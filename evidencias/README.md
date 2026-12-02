# Evidencias

Los archivos `.txt` contienen salidas reales de comandos, con fecha y hora.

- `01-pruebas-automatizadas.txt` — resultado de `python manage.py test` sobre PostgreSQL 16: 227 pruebas, OK.
- `02-compose-ps.txt` — estado de los tres contenedores.
- `03-docker-stats.txt` — consumo de CPU y memoria en reposo.
- `04-compose-config.txt` — validación del archivo de Compose.
- `05-check-deploy.txt` — `python manage.py check --deploy` sin advertencias.
- `06-dominio.txt` — resolución de `rompecabezas-g5.duckdns.org` a la IP pública.

Pendiente de capturar en la VM de Azure antes de la defensa:

- captura del navegador con el candado HTTPS y la fecha/hora visibles;
- `docker stats --no-stream` durante la prueba de carga;
- tres ejecuciones de `ab -n 300 -c 10` y una con `-c 20`, con su tabla de resultados;
- fallo controlado (síntoma, logs, causa, corrección y verificación);
- actualización conservando datos y demostración de `pg_dump` / `pg_restore` con copia fuera del servidor.
