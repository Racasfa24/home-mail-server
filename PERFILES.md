# Perfiles y archivos

El primer inicio redirige a `/perfiles`. Antes de entrar, crea el administrador desde la terminal del servidor.

```bash
docker compose up -d --build mail-archive caddy
docker compose exec -it mail-archive python profiles.py crear-admin
```

La instalación del homelab usa Caddy en <https://192.168.1.93/perfiles>. El puerto HTTP anterior (`http://192.168.1.93:8080`) solo redirige a HTTPS. La app no publica su puerto directamente. Antes de iniciar sesión, instala el certificado de confianza como se indica en **HTTPS local**.

El administrador puede crear y desactivar perfiles, conectar Gmail y cargar respaldos para perfiles privados desde **Importar**. No tiene archivo propio ni puede abrir los correos o fotos de otras personas. Los perfiles normales solo consultan su archivo y cambian su contraseña; no pueden importar ni usar `/upload`. Desactivar un perfil conserva sus archivos y su base de datos. Los datos antiguos en `data/index.db`, `mail/` y `photos/` no aparecen en ningún perfil hasta migrarlos.

Tras 5 minutos sin actividad aparece una confirmación. **Sí, continuar** renueva la sesión; **No, salir** la cierra. Si no hay respuesta en 1 minuto, el servidor rechaza las rutas protegidas y devuelve a la selección de perfiles. Al instalar esta versión, las sesiones iniciadas con la versión anterior deberán volver a autenticarse.

## Archivo que ya existe en el homelab

Primero detén la aplicación y el trabajo de importación. Desde tu computadora, ejecuta `bash respaldar-homelab.sh /ruta/privada/al/respaldo`. El script copia los datos, archivos y credenciales por SSH, comprueba `PRAGMA integrity_check` de la base respaldada e informa cuántos correos y fotos contiene. La copia queda en tu computadora. Reinicia la aplicación si la migración no se hará inmediatamente.

Después de verificar el respaldo, despliega el código nuevo, crea el administrador y crea el perfil normal dueño de la cuenta de Gmail existente. Detén nuevamente la aplicación y ejecuta desde `/srv/mail-archive` en el servidor `docker compose run --rm archive python migrar_archivo_existente.py ID --root /`. El comando copia la base al perfil, enlaza sus archivos y miniaturas sin borrar los originales, y copia el token de Gmail al directorio privado. Se niega a sobrescribir un perfil que ya tiene datos. Reinicia la aplicación y comprueba correos, adjuntos y fotos con ese perfil. No retires los originales del servidor hasta completar esa revisión.

## Probar en tu computadora

Desde la carpeta del proyecto, ejecuta `bash probar-local.sh`. El script crea `.local-test/` para los datos de prueba y abre el servicio solo en `127.0.0.1:8081`. No monta los directorios reales del proyecto ni las credenciales de Gmail. Luego crea el primer administrador con `docker exec -it mail-archive-local python profiles.py crear-admin` y visita <http://127.0.0.1:8081/perfiles>. Una vez dentro, abre **Administrar perfiles** para crear más personas. Cada contraseña debe tener al menos 12 caracteres.

Para detener la prueba, ejecuta `docker stop mail-archive-local`. Los datos de prueba quedan en `.local-test/` para la siguiente ejecución.
Si cambias el código, detén el contenedor y vuelve a ejecutar `bash probar-local.sh` para reconstruir la imagen.

Cada perfil normal nuevo recibe una base de datos propia en `data/profiles/ID/index.db`. Sus correos y fotos se guardan en `mail/profiles/ID`, `attachments/profiles/ID` y `photos/profiles/ID`. El administrador selecciona ese perfil como destino en **Importar**. La ruta anterior `/upload` ya no está disponible para los perfiles.

Desde **Importar**, el administrador selecciona un perfil privado, ve si Gmail ya está conectado, inicia el respaldo de sus correos y consulta si terminó. Para Google Fotos, la persona dueña solicita la exportación en Google Takeout, espera el correo de Google y entrega cada ZIP al administrador para subirlo desde el formulario. El servidor procesa cada ZIP y genera miniaturas en segundo plano. Admite una parte de hasta 10 GB por vez; selecciona partes de 10 GB en Takeout. Al terminar, el ZIP subido se elimina del servidor y permanecen las fotos importadas. Google no ofrece una API para solicitar desde esta web el archivo completo de Takeout; la solicitud y descarga se hacen en Google.

Para que los ZIP no atraviesen un proxy externo, el administrador puede abrir **Importar** desde la URL HTTPS local del homelab.

Para conectar Gmail a un perfil sin copiar credenciales fuera del servidor, abre un túnel SSH desde tu computadora en una primera terminal.

```bash
ssh -N -L 8765:127.0.0.1:8765 rafael-castillejos@192.168.1.93
```

El administrador, en una segunda terminal, entra al servidor y ejecuta desde `/srv/mail-archive` el siguiente comando. Sustituye `ID` por el número de un perfil privado activo mostrado en **Importar**.

```bash
docker compose run --rm -p 127.0.0.1:8765:8765 -e PROFILE_ID=ID -e GMAIL_OAUTH_PORT=8765 archive python auth_gmail.py
```

Abre en el navegador de tu computadora la URL de Google que aparezca en esa segunda terminal. La persona dueña de ese perfil debe iniciar sesión con su propia cuenta. Comprueba que la dirección mostrada al final pertenece a ese perfil. Al terminar, cierra el túnel SSH con Ctrl+C. El token queda en `data/profiles/ID/token.json` del servidor. El comando usa la credencial montada en `/credentials` y guarda el token en `/data`. Vuelve a **Importar**, selecciona el perfil y pulsa **Iniciar respaldo de correos**. Los registros de los trabajos de la web se guardan en `data/profiles/ID/import.log`.

El trabajo `archive` de Docker Compose recorre los perfiles normales activos con token de Gmail y omite al administrador. El cron mensual existente puede seguir ejecutando `docker compose run --rm archive`. Una importación directa sin ID se detiene para evitar mezclar datos.

La importación de Google Photos continúa siendo manual mediante Google Takeout. [Google retiró el acceso automático a toda la biblioteca mediante la API](https://developers.google.com/photos/support/updates). Coloca el ZIP de cada persona en `photos-import/` del servidor y ejecuta, desde `/srv/mail-archive`, `docker compose run --rm -e PROFILE_ID=ID -e ARCHIVE_ROOT=/ -e TAKEOUT_ZIP=/photos-import/archivo.zip archive python archive_photos.py`. Después genera las miniaturas con `docker compose run --rm -e PROFILE_ID=ID -e ARCHIVE_ROOT=/ archive python generate_thumbnails.py`. El importador exige que el perfil exista y guarda sus fotos e índice en su espacio privado.

## HTTPS local

Desde tu computadora, copia la configuración con `bash desplegar-homelab.sh`. En el servidor, desde `/srv/mail-archive`, ejecuta `docker compose config --quiet` y luego `docker compose up -d --build mail-archive caddy`. Conserva el directorio `caddy-data/` del servidor: contiene la autoridad local y su clave privada. No copies ni compartas `root.key`. Si se pierde ese directorio, los dispositivos tendrán que confiar en un certificado nuevo.

Caddy crea el certificado para `192.168.1.93` y lo renueva automáticamente. Para obtener **solo el certificado público** en tu computadora, ejecuta desde este proyecto:

```bash
ssh rafael-castillejos@192.168.1.93 'cd /srv/mail-archive && docker compose exec -T caddy cat /data/caddy/pki/authorities/local/root.crt' > /tmp/mail-archive-root.crt
openssl x509 -in /tmp/mail-archive-root.crt -noout -fingerprint -sha256 -subject
```

En esta computadora con CachyOS, instala la autoridad en el sistema y actualiza el almacén de certificados:

```bash
sudo trust anchor /tmp/mail-archive-root.crt
sudo update-ca-trust
```

En Ubuntu, el procedimiento equivalente es:

```bash
sudo cp /tmp/mail-archive-root.crt /usr/local/share/ca-certificates/mail-archive.crt
sudo update-ca-certificates
```

Algunos navegadores, incluido Firefox según su configuración, usan un almacén de certificados propio. Importa `/tmp/mail-archive-root.crt` en **Autoridades** del navegador si aún aparece una advertencia. En teléfonos o computadoras de otras personas, copia únicamente `root.crt` e instálalo como autoridad de confianza en cada dispositivo. Confirma la huella SHA-256 con la del servidor antes de instalarlo. Después visita <https://192.168.1.93/perfiles> y comprueba que el navegador muestra una conexión segura. No ignores una advertencia de certificado para escribir la contraseña.

El acceso se mantiene limitado a la red local. Si cambia la IP del servidor, actualiza `Caddyfile` y los puertos publicados de `docker-compose.yml`, y vuelve a desplegar. Para revertir esta configuración, restaura la versión anterior de esos dos archivos y recrea el servicio web; los archivos de los perfiles no se modifican.
