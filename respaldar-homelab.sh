#!/usr/bin/env bash
set -euo pipefail

# Ejecutar desde esta computadora después de pausar la app y las importaciones.
destino="${1:?Uso: bash respaldar-homelab.sh /ruta/privada/al/respaldo}"
remoto='rafael-castillejos@192.168.1.93'
mkdir -p -m 700 "$destino"
chmod 700 "$destino"

rsync -a --partial --info=progress2 --relative -e ssh \
  "$remoto:/srv/mail-archive/./data" \
  "$remoto:/srv/mail-archive/./mail" \
  "$remoto:/srv/mail-archive/./attachments" \
  "$remoto:/srv/mail-archive/./photos" \
  "$remoto:/srv/mail-archive/./thumbnails" \
  "$remoto:/srv/mail-archive/./credentials" \
  "$remoto:/srv/mail-archive/./oauth" \
  "$destino/"

resultado="$(sqlite3 "$destino/data/index.db" 'PRAGMA integrity_check;')"
if [[ "$resultado" != ok ]]; then
  echo "La base respaldada no pasó integrity_check: $resultado" >&2
  exit 1
fi

printf 'Base de datos verificada. Respaldo en %s\n' "$destino"
sqlite3 "$destino/data/index.db" \
  "SELECT 'Correos', count(*) FROM messages UNION ALL SELECT 'Fotos', count(*) FROM photos;"
python3 "$(dirname "$0")/app/verificar_respaldo.py" "$destino"
