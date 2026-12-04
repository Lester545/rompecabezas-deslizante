# Rompecabezas deslizante — Proyecto Final de Arquitectura de Computadoras

Juego web de un solo jugador: ordenar fichas numeradas deslizándolas hacia el hueco.
Tres niveles con tiempo y límite de movimientos en el servidor, usuarios, perfil con
estadísticas, historial paginado, clasificación top 10, efectos sintetizados y música de fondo durante la partida.

Grupo 5 · Asignatura: Arquitectura de Computadoras · Catedrático: Ing. Ricardo Enrique Lagos Mendoza.

## Integrantes

| # | Nombre | Número de cuenta |
|---|---|---|
| 1 | DOLORES GABRIELA HERNANDEZ ARGUETA | 201510011174 |
| 2 | JOEL ALEXANDER BANEGAS | 202510010424 |
| 3 | JOSEPH AHUDIZALAN GALDAMEZ ALVAREZ | 202020010040 |
| 4 | JUNIOR ALEXANDER ORTIZ | 201730010212 |
| 5 | JUNIOR GEOVANY ROSALES PEREZ | 202320010336 |
| 6 | LESTER GERARDO AGUIRRE MACHADO | 202510010721 |
| 7 | VICTOR BERNARDO DUBON | 201210011528 |
| 8 | VICTOR MANUEL ESTRADA DEL CID | 202120010333 |

## Reglas y parámetros

| Nivel | Tablero | Movimientos de mezcla | Tiempo | Límite de movimientos | Resaltar fichas | Multiplicador |
|---|---|---|---|---|---|---|
| Fácil | 3 × 3 | 40 | 180 s | 300 | Sí | ×1.0 |
| Normal | 4 × 4 | 100 | 420 s | 700 | No | ×1.5 |
| Difícil | 5 × 5 | 200 | 720 s | 1500 | No | ×2.0 |

Se gana al dejar las fichas en orden con el hueco al final, dentro del tiempo y del
límite de movimientos. Se pierde por tiempo agotado, por límite de movimientos o por
abandono. Después de terminar, el servidor responde **409** a cualquier acción nueva.
Los tres niveles están disponibles desde el inicio.

Puntaje, calculado y guardado en el servidor solo al ganar:

```
puntaje = (1500 + 2 * segundos_restantes - 1 * movimientos) * multiplicador
mínimo = 100 * multiplicador
```

El tiempo oficial es el del servidor; recargar la página no reinicia la partida.
Los movimientos llevan un número de secuencia: repetir uno no lo aplica dos veces.
Consultar una partida ajena devuelve **404**.

## Arquitectura

```
Navegador --HTTPS--> Caddy (80/443) --127.0.0.1:8081--> proxy nginx --red edge--> web (Gunicorn + Django) --red backend internal--> db (PostgreSQL 16)
                                                                    |                         |
                                                             volumen static_data        volumen pg_data
```

- `web`: Gunicorn con varios workers, usuario `app` (uid 1000), sin root.
- `db`: PostgreSQL 16, sin puertos publicados.
- `proxy`: nginx; publica solo `127.0.0.1:8081`. Caddy termina TLS y reenvía.
- Red `backend` marcada como `internal: true`; la base no es alcanzable desde el proxy.
- Volúmenes con nombre: `pg_data` y `static_data`.
- Límites con `deploy.resources.limits` en los tres servicios.
- `DEBUG=0`, secretos en `.env` (nunca versionado), `.env.example` completo.

## Ejecución local con Docker

```powershell
Copy-Item .env.example .env
# editar DJANGO_SECRET_KEY y POSTGRES_PASSWORD
docker compose up -d --build
docker compose ps
```

Abrir `http://localhost:8081`. Para detener conservando los datos: `docker compose down`.
Para borrar la base: `docker compose down -v`.

## Pruebas automatizadas

```powershell
docker compose exec web python manage.py test
```

La suite cubre lógica del juego, resolubilidad de 1000 mezclas por nivel, fórmula de
puntaje, tiempo agotado, rechazo tras finalizar, idempotencia, privacidad, perfil,
volúmenes de audio e historial paginado.

## Usuario de prueba

```powershell
docker compose exec web python manage.py crear_usuario_prueba
```

Usuario: `jugador_prueba` · Contraseña: `Demo-G5-2026aB!`

## Despliegue en Azure

- Proveedor: Azure for Students.
- VM: Ubuntu Server 24.04.5 LTS, tamaño Standard_B2als_v2 (2 vCPU / 4 GB), región Belgium Central.
- IP pública: 9.160.32.154.
- Nombre DNS: `rompecabezas-g5.duckdns.org` (registro A hacia la IP).
- HTTPS: Caddy 2.11.9 con certificado automático de Let's Encrypt.
- Puertos: 22 (SSH por llave), 80 y 443. El 8080 se habilitó como alternativa porque
  el proveedor de internet de casa bloquea la salida por el 22; no sustituye al 22.
- Docker Engine 29.10.1 y Docker Compose v5.8.1 instalados desde el repositorio oficial.

Pasos de despliegue y administración (secciones 6.6 y 7 de la guía):

```powershell
docker compose build web
docker compose up -d
docker compose ps
docker network ls
docker volume ls
docker compose exec web python manage.py migrate
docker compose exec web python manage.py collectstatic --noinput
python manage.py check --deploy
docker compose logs -f web
docker compose stop web
docker compose start web
docker compose restart web
docker compose down          # conserva datos
docker compose up -d
# respaldo
docker compose exec -T db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc > respaldo.dump
# recuperación
docker compose exec -T db pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists < respaldo.dump
```

El respaldo debe copiarse fuera del servidor (por ejemplo con `scp`).

## Evidencias

Las capturas y salidas de comandos se entregan en `evidencias/`. Las salidas que aún
deben capturarse en el servidor (docker stats en reposo y bajo carga, ApacheBench,
fallo controlado, restauración) están señaladas como pendientes en el informe técnico
de `docs/INFORME_TECNICO.pdf`.

## Documentación

- `docs/INFORME_TECNICO.pdf` — informe técnico (24 páginas).
- `docs/PRESENTACION.pptx` — presentación (13 diapositivas).
- `docs/BITACORA_IA.md` — bitácora de uso de inteligencia artificial.
- `CREDITOS.md` — procedencia y licencias de recursos.
