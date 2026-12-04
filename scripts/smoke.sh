#!/usr/bin/env bash
# Prueba de humo contra los servicios en ejecución a través del proxy.
# Uso: scripts/smoke.sh   (BASE_URL por defecto http://localhost:${PROXY_PORT:-8080})
set -u

BASE_URL="${BASE_URL:-http://localhost:${PROXY_PORT:-8080}}"
JAR="$(mktemp)"
trap 'rm -f "$JAR"' EXIT
FAILURES=0

check() {
  local label="$1" expected="$2" actual="$3"
  if [ "$expected" = "$actual" ]; then
    echo "PASS  $label ($actual)"
  else
    echo "FAIL  $label (expected $expected, got $actual)"
    FAILURES=$((FAILURES + 1))
  fi
}

status() { curl -s -o /dev/null -w '%{http_code}' "$@"; }

# 1. Todos los servicios informan de salud (permitir hasta 60 s para que se estabilicen las comprobaciones).
unhealthy=""
for _ in $(seq 1 30); do
  unhealthy="$(docker compose ps --format '{{.Service}} {{.Health}}' | awk '$2 != "healthy"')"
  [ -z "$unhealthy" ] && break
  sleep 2
done
check "all services healthy" "" "$unhealthy"

# 2. El punto de verificación de salud y los archivos estáticos se sirven a través del proxy.
check "GET /healthz/" 200 "$(status "$BASE_URL/healthz/")"
check "static CSS served by nginx" 200 "$(status "$BASE_URL/static/admin/css/base.css")"
ctype="$(curl -s -o /dev/null -w '%{content_type}' "$BASE_URL/static/admin/css/base.css")"
check "static CSS content type" "text/css" "${ctype%%;*}"

# 3. Páginas del sitio, control de acceso y un inicio de sesión POST con CSRF a través del proxy.
check "GET /" 200 "$(status "$BASE_URL/")"
check "static site.css served by nginx" 200 "$(status "$BASE_URL/static/css/site.css")"
check "static game.js served by nginx" 200 "$(status "$BASE_URL/static/js/game.js")"
jstype="$(curl -s -o /dev/null -w '%{content_type}' "$BASE_URL/static/js/game.js")"
case "${jstype%%;*}" in
  text/javascript | application/javascript) jstype="javascript" ;;
esac
check "static game.js content type" "javascript" "$jstype"
check "static sound.js served by nginx" 200 "$(status "$BASE_URL/static/js/sound.js")"
jstype="$(curl -s -o /dev/null -w '%{content_type}' "$BASE_URL/static/js/sound.js")"
case "${jstype%%;*}" in
  text/javascript | application/javascript) jstype="javascript" ;;
esac
check "static sound.js content type" "javascript" "$jstype"
check "anonymous /jugar/ redirects" 302 "$(status "$BASE_URL/jugar/")"
check "anonymous /perfil/ redirects" 302 "$(status "$BASE_URL/perfil/")"
check "anonymous /clasificacion/ redirects" 302 "$(status "$BASE_URL/clasificacion/")"

smoke_pass="smoke-$(date +%s)-Aa1!"
docker compose exec -T web python manage.py shell -c "
from django.contrib.auth import get_user_model
U = get_user_model()
u, _ = U.objects.get_or_create(username='smoke_user', defaults={'email': 'smoke_user@example.com'})
u.set_password('$smoke_pass')
u.save()
" >/dev/null

# Empezar desde cero: sin partidas, para que el usuario esté en Fácil y pueda iniciarla.
docker compose exec -T web python manage.py shell -c "
from game.models import Game
Game.objects.filter(user__username='smoke_user').delete()
" >/dev/null

curl -s -c "$JAR" -o /dev/null "$BASE_URL/cuentas/entrar/"
token="$(awk '$6 == "csrftoken" {print $7}' "$JAR")"
code="$(curl -s -b "$JAR" -c "$JAR" -o /dev/null -w '%{http_code}' \
  -H "Origin: $BASE_URL" -H "Referer: $BASE_URL/cuentas/entrar/" \
  --data-urlencode "csrfmiddlewaretoken=$token" \
  --data-urlencode "username=smoke_user" \
  --data-urlencode "password=$smoke_pass" \
  "$BASE_URL/cuentas/entrar/")"
check "login POST with CSRF through proxy" 302 "$code"
check "authenticated /jugar/ is reachable" 200 "$(status -b "$JAR" "$BASE_URL/jugar/")"
check "authenticated /perfil/ is reachable" 200 "$(status -b "$JAR" "$BASE_URL/perfil/")"
check "authenticated /clasificacion/ is reachable" 200 "$(status -b "$JAR" "$BASE_URL/clasificacion/")"

# 4. Juego: selección de nivel, inicio (POST + CSRF), vista del tablero, estado JSON y movimiento.
check "anonymous game API redirects" 302 "$(status "$BASE_URL/jugar/api/partidas/1/")"
token="$(awk '$6 == "csrftoken" {print $7}' "$JAR")"
code="$(curl -s -b "$JAR" -c "$JAR" -o /dev/null -w '%{http_code}' \
  -H "Origin: $BASE_URL" -H "Referer: $BASE_URL/jugar/" \
  -H "X-CSRFToken: $token" -X POST "$BASE_URL/jugar/facil/empezar/")"
check "start Easy by POST with CSRF redirects" 303 "$code"
check "start by GET is rejected" 405 "$(status -b "$JAR" "$BASE_URL/jugar/facil/empezar/")"

page="$(curl -s -b "$JAR" "$BASE_URL/jugar/facil/")"
game_id=""
if [[ "$page" =~ \"id\":\ *([0-9]+) ]]; then game_id="${BASH_REMATCH[1]}"; fi
check "board page embeds a game id" "yes" "$([ -n "$game_id" ] && echo yes || echo no)"
check "board page loads game.js as a module" "yes" "$([[ "$page" == *'type="module" src="/static/js/game.js"'* ]] && echo yes || echo no)"
check "board page loads sound.js as a module" "yes" "$([[ "$page" == *'type="module" src="/static/js/sound.js"'* ]] && echo yes || echo no)"

state="$(curl -s -b "$JAR" -o /dev/null -w '%{http_code} %{content_type}' "$BASE_URL/jugar/api/partidas/$game_id/")"
check "state GET returns JSON" "200 application/json" "${state%%;*}"

token="$(awk '$6 == "csrftoken" {print $7}' "$JAR")"
move_url="$BASE_URL/jugar/api/partidas/$game_id/mover/"
move="$(curl -s -b "$JAR" -c "$JAR" -o /dev/null -w '%{http_code} %{content_type}' \
  -H "Origin: $BASE_URL" -H "Referer: $BASE_URL/jugar/facil/" \
  -H "X-CSRFToken: $token" -H "Content-Type: application/json" \
  --data '{"tile": 1, "seq": 1}' "$move_url")"
check "move POST with X-CSRFToken returns JSON" "200 application/json" "${move%%;*}"
code="$(curl -s -b "$JAR" -o /dev/null -w '%{http_code}' \
  -H "Origin: $BASE_URL" -H "Content-Type: application/json" \
  --data '{"tile": 1, "seq": 2}' "$move_url")"
check "move POST without CSRF token is rejected" 403 "$code"

if [ "$FAILURES" -gt 0 ]; then
  echo "$FAILURES check(s) failed"
  exit 1
fi
echo "Smoke test passed"
