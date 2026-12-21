#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
mkdir -p .local-test/{data,mail,attachments,photos,photos-inbox,thumbnails,logs}

docker build -t mail-archive-local .
docker run --rm -d --name mail-archive-local \
  -p 127.0.0.1:8081:8080 \
  -v "$PWD/.local-test/data:/data" \
  -v "$PWD/.local-test/mail:/mail" \
  -v "$PWD/.local-test/attachments:/attachments" \
  -v "$PWD/.local-test/photos:/photos" \
  -v "$PWD/.local-test/photos-inbox:/photos-inbox" \
  -v "$PWD/.local-test/thumbnails:/thumbnails" \
  -v "$PWD/.local-test/logs:/logs" \
  mail-archive-local

echo 'Abre http://127.0.0.1:8081/perfiles'
echo 'Si es la primera vez, crea el administrador con:'
echo 'docker exec -it mail-archive-local python profiles.py crear-admin'
echo 'Para detener la prueba: docker stop mail-archive-local'
