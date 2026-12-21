#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
rsync -a --exclude '__pycache__/' --exclude '*.pyc' \
  app docker-compose.yml Caddyfile .dockerignore PERFILES.md \
  rafael-castillejos@192.168.1.93:/srv/mail-archive/

echo 'Configuración copiada. Ejecuta docker compose up -d para activar HTTPS.'
