"""Importaciones de perfiles privados iniciadas por el administrador."""
from contextlib import closing
import fcntl
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from flask import abort, redirect, render_template, request, url_for

from profiles import archive_path, connect, profile

INBOX = Path('/photos-inbox')
MAX_ZIP_SIZE = 10 * 1024 ** 3
MAX_UNCOMPRESSED = 50 * 1024 ** 3


def import_target():
    user = profile()
    if user is None:
        abort(401)
    if not user['admin']:
        abort(403)
    source = request.form if request.method == 'POST' else request.args
    identifier = source.get('profile_id', type=int)
    if identifier is None:
        abort(400, 'Selecciona un perfil privado.')
    with closing(connect()) as db:
        target = db.execute('SELECT id, name FROM profiles WHERE id=? AND active=1 AND admin=0',
                            (identifier,)).fetchone()
    if target is None:
        abort(404)
    return target


def job_file(identifier):
    return Path('/data/profiles') / str(identifier) / 'import-job.json'


def write_job(identifier, state):
    destination = job_file(identifier)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + '.' + secrets.token_hex(4))
    temporary.write_text(json.dumps(state), encoding='utf-8')
    temporary.replace(destination)


def read_job(identifier):
    try:
        state = json.loads(job_file(identifier).read_text(encoding='utf-8'))
    except (FileNotFoundError, ValueError):
        return None
    if state['status'] == 'running':
        try:
            os.kill(state['pid'], 0)
        except (ProcessLookupError, TypeError):
            return {**state, 'status': 'interrupted'}
    if state['status'] == 'queued' and time.time() - state['started'] > 60:
        return {**state, 'status': 'interrupted'}
    return state


def start_job(identifier, kind, zip_path=None):
    directory = job_file(identifier).parent
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'import-start.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        current = read_job(identifier)
        if current and current['status'] in {'queued', 'running'}:
            return False
        job_id = secrets.token_hex(12)
        write_job(identifier, {'id': job_id, 'kind': kind, 'status': 'queued', 'started': time.time()})
        with (directory / 'import.log').open('a') as log:
            try:
                subprocess.Popen(
                    [sys.executable, __file__, 'worker', str(identifier), kind, job_id,
                     str(zip_path) if zip_path else ''],
                    stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            except OSError:
                write_job(identifier, {'id': job_id, 'kind': kind, 'status': 'error', 'started': time.time()})
                raise
    return True


def run_worker(identifier, kind, job_id, zip_name):
    os.umask(0o077)
    state = {'id': job_id, 'kind': kind, 'status': 'running',
             'started': time.time(), 'pid': os.getpid()}
    write_job(identifier, state)
    os.environ['PROFILE_ID'] = str(identifier)
    os.environ['ARCHIVE_ROOT'] = '/'
    zip_path = Path(zip_name) if zip_name else None
    private_inbox = INBOX / 'profiles' / str(identifier)
    try:
        if kind == 'mail':
            from archive import main
            main()
        elif kind == 'photos':
            if not zip_path or not zip_path.is_relative_to(private_inbox) or not zip_path.is_file():
                raise ValueError('ZIP fuera del perfil')
            os.environ['TAKEOUT_ZIP'] = str(zip_path)
            from archive_photos import main as import_photos
            from generate_thumbnails import main as make_thumbnails
            import_photos()
            make_thumbnails()
        else:
            raise ValueError('Tipo de importación inválido')
    except BaseException:
        import traceback
        traceback.print_exc()
        state['status'] = 'error'
    else:
        state['status'] = 'done'
    finally:
        if kind == 'photos' and zip_path and zip_path.is_relative_to(private_inbox):
            zip_path.unlink(missing_ok=True)
        state['finished'] = time.time()
        write_job(identifier, state)


def install(app):
    @app.route('/importar')
    def imports_page():
        with closing(connect()) as db:
            targets = db.execute('SELECT id, name FROM profiles WHERE active=1 AND admin=0 ORDER BY name').fetchall()
        target = import_target() if request.args.get('profile_id') else None
        identifier = target['id'] if target else None
        return render_template(
            'profile_imports.html',
            targets=targets,
            target=target,
            connected=archive_path('/data', identifier).joinpath('token.json').is_file() if target else False,
            job=read_job(identifier) if target else None,
        )

    @app.route('/importar/correos', methods=['POST'])
    def imports_mail():
        identifier = import_target()['id']
        if not archive_path('/data', identifier).joinpath('token.json').is_file():
            abort(400, 'Conecta Gmail antes de importar correos.')
        if not start_job(identifier, 'mail'):
            abort(409, 'Ya hay una importación en curso.')
        return redirect(url_for('imports_page', profile_id=identifier))

    @app.route('/importar/fotos', methods=['POST'])
    def imports_photos():
        identifier = import_target()['id']
        current = read_job(identifier)
        if current and current['status'] in {'queued', 'running'}:
            abort(409, 'Ya hay una importación en curso.')
        if request.content_length and shutil.disk_usage(INBOX).free < request.content_length * 2:
            abort(507, 'No hay espacio suficiente para recibir el ZIP.')
        upload = request.files.get('zip')
        if upload is None or not upload.filename.lower().endswith('.zip'):
            abort(400, 'Selecciona un archivo ZIP de Google Takeout.')
        directory = archive_path(INBOX, identifier)
        directory.mkdir(parents=True, exist_ok=True)
        destination = directory / f'{secrets.token_hex(16)}.zip'
        launched = False
        try:
            size = 0
            with destination.open('xb') as target:
                while chunk := upload.stream.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_ZIP_SIZE:
                        abort(413, 'El ZIP excede 10 GB. Solicita partes de 10 GB en Takeout.')
                    target.write(chunk)
            with ZipFile(destination) as archive:
                if sum(item.file_size for item in archive.infolist()) > MAX_UNCOMPRESSED:
                    abort(413, 'El ZIP contiene más de 50 GB descomprimidos.')
        except (BadZipFile, OSError):
            abort(400, 'El archivo no es un ZIP válido.')
        else:
            launched = start_job(identifier, 'photos', destination)
            if not launched:
                abort(409, 'Ya hay una importación en curso.')
        finally:
            if not launched:
                destination.unlink(missing_ok=True)
        return redirect(url_for('imports_page', profile_id=identifier))


if __name__ == '__main__' and len(sys.argv) == 6 and sys.argv[1] == 'worker':
    run_worker(int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5])
