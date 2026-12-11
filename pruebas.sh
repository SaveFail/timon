#!/usr/bin/env bash
# Pruebas de humo de Timón. Levanta una instancia aparte en el puerto 8099 con
# datos temporales; no toca tus tareas ni tus terminales.
set -uo pipefail
cd "$(dirname "$0")"

PUERTO=8099
BASE="http://127.0.0.1:$PUERTO"
DATOS="$(mktemp -d /tmp/timon-pruebas.XXXXXX)"
LOG="$DATOS/servidor.log"
PASA=0
FALLA=0

TIMON_PUERTO=$PUERTO TIMON_DATOS="$DATOS" python3 servidor.py >"$LOG" 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null; wait $PID 2>/dev/null; rm -rf "$DATOS"' EXIT

for _ in $(seq 1 40); do
  curl -sf "$BASE/api/estado" >/dev/null 2>&1 && break
  sleep 0.2
done

comprobar() { # nombre, esperado, real
  if [ "$2" = "$3" ]; then PASA=$((PASA+1)); printf '  ok   %s\n' "$1"
  else FALLA=$((FALLA+1)); printf '  FALLA %s\n        esperado: %s\n        obtenido: %s\n' "$1" "$2" "$3"; fi
}

json() { python3 -c "import json,sys;d=json.load(sys.stdin);print($1)" 2>/dev/null; }

echo "Timón · pruebas"

comprobar "estado responde" "True" "$(curl -s "$BASE/api/estado" | json 'd["ok"]')"
comprobar "lista de tareas" "True" "$(curl -s "$BASE/api/tareas" | json 'd["ok"]')"

TAREA=$(curl -s -X POST "$BASE/api/tareas" -H 'Content-Type: application/json' \
  -d '{"titulo":"Prueba automática","proyecto":"timon","pasos":["uno","dos"]}' | json 'd["tarea"]["id"]')
comprobar "crear tarea" "8" "${#TAREA}"

comprobar "pasos guardados" "2" "$(curl -s "$BASE/api/tareas" | json '[t for t in d["tareas"] if t["id"]=="'"$TAREA"'"][0]["pasos"].__len__()')"

curl -s -X POST "$BASE/api/tareas/$TAREA" -H 'Content-Type: application/json' \
  -d '{"estado":"hecha"}' >/dev/null
comprobar "marcar hecha" "hecha" "$(curl -s "$BASE/api/tareas" | json '[t for t in d["tareas"] if t["id"]=="'"$TAREA"'"][0]["estado"]')"

curl -s -X POST "$BASE/api/tareas/$TAREA" -H 'Content-Type: application/json' \
  -d '{"pasos":[{"texto":"uno","hecho":true},{"texto":"dos","hecho":false}]}' >/dev/null
comprobar "paso completado" "True" "$(curl -s "$BASE/api/tareas" | json '[t for t in d["tareas"] if t["id"]=="'"$TAREA"'"][0]["pasos"][0]["hecho"]')"

curl -s -X DELETE "$BASE/api/tareas/$TAREA" >/dev/null
comprobar "borrar tarea" "0" "$(curl -s "$BASE/api/tareas" | json '[t for t in d["tareas"] if t["id"]=="'"$TAREA"'"].__len__()')"

TERM=$(curl -s -X POST "$BASE/api/terminales" -H 'Content-Type: application/json' \
  -d '{"titulo":"eco"}' | json 'd["terminal"]["id"]')
comprobar "crear terminal" "9" "${#TERM}"

sleep 0.5
curl -s -X POST "$BASE/api/terminales/$TERM/entrada" -H 'Content-Type: application/json' \
  -d '{"datos":"echo TIMON-ECO\n"}' >/dev/null
sleep 0.5
SALIDA=$(timeout 3 curl -sN "$BASE/api/terminales/$TERM/flujo" | grep -c 'TIMON-ECO')
comprobar "la terminal responde" "1" "$SALIDA"

comprobar "redimensionar" "200" "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE/api/terminales/$TERM/tamano" -H 'Content-Type: application/json' -d '{"cols":90,"filas":24}')"
comprobar "cerrar terminal" "200" "$(curl -s -o /dev/null -w '%{http_code}' -X DELETE "$BASE/api/terminales/$TERM")"

comprobar "id inexistente" "404" "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE/api/terminales/nope/entrada" -H 'Content-Type: application/json' -d '{"datos":"x"}')"

EQUIPO=$(curl -s -X POST "$BASE/api/equipos" -H 'Content-Type: application/json' \
  -d '{"nombre":"Equipo de prueba","host":"192.0.2.10","usuario":"timon","puerto":2222}' \
  | json 'd["equipo"]["id"]')
comprobar "crear equipo" "8" "${#EQUIPO}"
comprobar "equipo listado" "Equipo de prueba" \
  "$(curl -s "$BASE/api/equipos" | json '[e for e in d["equipos"] if e["id"]=="'"$EQUIPO"'"][0]["nombre"]')"
comprobar "equipo conserva id" "$EQUIPO" \
  "$(curl -s "$BASE/api/equipos" | json '[e for e in d["equipos"] if e["id"]=="'"$EQUIPO"'"][0]["id"]')"
comprobar "equipo sin host" "400" \
  "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE/api/equipos" -H 'Content-Type: application/json' -d '{"nombre":"sin host"}')"
comprobar "borrar equipo" "200" \
  "$(curl -s -o /dev/null -w '%{http_code}' -X DELETE "$BASE/api/equipos/$EQUIPO")"

comprobar "tarea inexistente" "404" "$(curl -s -o /dev/null -w '%{http_code}' -X DELETE "$BASE/api/tareas/nope")"
comprobar "ruta rara" "404" "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/api/no-existe")"
comprobar "travesía de rutas" "404" "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/../servidor.py")"
comprobar "cuerpo inválido" "400" "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE/api/tareas" -H 'Content-Type: application/json' -d '{malo}')"
comprobar "cuerpo no-objeto" "400" "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE/api/tareas" -H 'Content-Type: application/json' -d '[]')"
TAREA2=$(curl -s -X POST "$BASE/api/tareas" -H 'Content-Type: application/json' -d '{"titulo":"vacío"}' | json 'd["tarea"]["id"]')
comprobar "título vacío" "400" "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE/api/tareas/$TAREA2" -H 'Content-Type: application/json' -d '{"titulo":""}')"
curl -s -X DELETE "$BASE/api/tareas/$TAREA2" >/dev/null

TERM2=$(curl -s -X POST "$BASE/api/terminales" -H 'Content-Type: application/json' -d '{"titulo":"corta","argv":["bash","-lc","exit 0"]}' | json 'd["terminal"]["id"]')
sleep 0.8
comprobar "terminal terminada" "409" "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE/api/terminales/$TERM2/entrada" -H 'Content-Type: application/json' -d '{"datos":"x"}')"

NODO="$(command -v node || true)"
if [ -z "$NODO" ] && [ -x "$HOME/runtime/node-v26.13.0-linux-x64/bin/node" ]; then
  NODO="$HOME/runtime/node-v26.13.0-linux-x64/bin/node"
fi
if [ -n "$NODO" ] && [ -f pruebas-cliente.mjs ]; then
  SALIDA_CLIENTE="$("$NODO" pruebas-cliente.mjs 2>&1)"
  if echo "$SALIDA_CLIENTE" | grep -q "0 fallan"; then
    PASA=$((PASA+1)); echo "  ok   corrección del dictado"
  else
    FALLA=$((FALLA+1)); echo "  FALLA corrección del dictado"; echo "$SALIDA_CLIENTE" | tail -6
  fi
else
  echo "  (la corrección del dictado no se prueba: falta node en PATH)"
fi

if python3 - <<'PY' >/dev/null 2>&1
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gtk, Vte
PY
then
  SALIDA_NATIVA="$(python3 pruebas-native.py 2>&1)"
  if echo "$SALIDA_NATIVA" | grep -q "0 fallan"; then
    PASA=$((PASA+1)); echo "  ok   aplicación nativa (datos y dictado)"
  else
    FALLA=$((FALLA+1)); echo "  FALLA aplicación nativa"; echo "$SALIDA_NATIVA" | tail -8
  fi
else
  echo "  (la parte nativa no se prueba: faltan python3-gi / VTE)"
fi

echo
echo "  $PASA pasan · $FALLA fallan"
[ "$FALLA" -eq 0 ]
