"""Perfiles protegidos por contraseña y selección de archivo."""
import getpass
from contextlib import closing
import os
import secrets
import sqlite3
import sys
import time
from pathlib import Path

from flask import abort, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

DATA = Path('/data')
PROFILE_DB = DATA / 'profiles.db'
SECRET_FILE = DATA / 'session.key'
FAILURES = {}
IDLE_SECONDS = 300
SESSION_GRACE_SECONDS = 60
ADMIN_ENDPOINTS = {'profile_manage', 'profile_password', 'imports_page', 'imports_mail',
                   'imports_photos', 'profile_session_touch'}


def connect():
    db = sqlite3.connect(PROFILE_DB)
    db.row_factory = sqlite3.Row
    return db


def initialize():
    DATA.mkdir(parents=True, exist_ok=True)
    if not SECRET_FILE.exists():
        try:
            fd = os.open(SECRET_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, 'w') as file:
                file.write(secrets.token_hex(32))
    with closing(connect()) as db, db:
        db.execute('''CREATE TABLE IF NOT EXISTS profiles (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL, admin INTEGER NOT NULL DEFAULT 0,
            active INTEGER NOT NULL DEFAULT 1,
            version INTEGER NOT NULL DEFAULT 0)''')
    os.chmod(PROFILE_DB, 0o600)
    return SECRET_FILE.read_text().strip()


def profile():
    identifier = session.get('profile_id')
    if not identifier:
        return None
    with closing(connect()) as db, db:
        return db.execute('SELECT * FROM profiles WHERE id=? AND active=1 AND version=?',
                          (identifier, session.get('profile_version'))).fetchone()


def archive_id():
    user = profile()
    if user is None:
        abort(401)
    if user['admin']:
        abort(403)
    return user['id']


def archive_path(root, identifier=None):
    identifier = archive_id() if identifier is None else identifier
    return Path(root) / 'profiles' / str(identifier)


def csrf():
    if 'csrf' not in session:
        session['csrf'] = secrets.token_urlsafe(32)
    return session['csrf']


def install(app):
    app.secret_key = initialize()
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                      SESSION_COOKIE_SECURE=os.environ.get('PROFILE_COOKIE_SECURE') == 'true')

    @app.before_request
    def protect():
        if request.endpoint in {'profile_picker', 'profile_login', 'profile_logout'}:
            if request.endpoint == 'profile_picker' and session.get('last_activity') is not None and time.time() - session['last_activity'] >= IDLE_SECONDS + SESSION_GRACE_SECONDS:
                session.clear()
            if request.method == 'POST' and request.form.get('csrf') != csrf():
                abort(400)
            return
        if request.endpoint in {'static', 'mail_archive_ui.static'}:
            return
        if session.get('profile_id') and (session.get('last_activity') is None or time.time() - session['last_activity'] >= IDLE_SECONDS + SESSION_GRACE_SECONDS):
            session.clear()
        user = profile()
        if user is None:
            if request.endpoint == 'profile_session_touch' or request.path.startswith(('/mail-archive-ui/photos/', '/photos/', '/attachment/', '/download/')):
                abort(401)
            return redirect(url_for('profile_picker'))
        if request.method == 'POST' and request.form.get('csrf') != csrf():
            abort(400)
        if user['admin'] and request.endpoint not in ADMIN_ENDPOINTS:
            abort(403)
        if not user['admin'] and (request.endpoint in {'profile_manage', 'imports_page', 'imports_mail', 'imports_photos', 'upload_photos'} or request.endpoint and request.endpoint.startswith('profile_') and request.endpoint not in {'profile_password', 'profile_session_touch'}):
            abort(403)
        if request.method == 'POST' and request.endpoint != 'profile_session_touch':
            session['last_activity'] = time.time()

    @app.context_processor
    def profile_context():
        return {'active_profile': profile(), 'csrf_token': csrf,
                'session_idle_age': max(0, time.time() - session.get('last_activity', time.time()))}

    @app.after_request
    def private_response(response):
        if request.endpoint not in {'static', 'mail_archive_ui.static'}:
            response.headers['Cache-Control'] = 'private, no-store'
        return response

    @app.route('/profiles')
    @app.route('/perfiles')
    def profile_picker():
        with closing(connect()) as db, db:
            users = db.execute('SELECT id, name FROM profiles WHERE active=1 ORDER BY name').fetchall()
        return render_template('profiles.html', profiles=users)

    @app.route('/profiles/login', methods=['POST'])
    @app.route('/perfiles/entrar', methods=['POST'])
    def profile_login():
        identifier = request.form.get('profile_id', type=int)
        password = request.form.get('password', '')
        key = (request.remote_addr, identifier)
        recent = [t for t in FAILURES.get(key, []) if time.monotonic() - t < 300]
        if len(recent) >= 5:
            return render_template('profiles.html', profiles=_users(), selected_id=identifier, error='Espera cinco minutos antes de intentarlo de nuevo.'), 429
        with closing(connect()) as db, db:
            user = db.execute('SELECT * FROM profiles WHERE id=? AND active=1', (identifier,)).fetchone()
        if not user or not check_password_hash(user['password_hash'], password):
            FAILURES[key] = recent + [time.monotonic()]
            return render_template('profiles.html', profiles=_users(), selected_id=identifier, error='Perfil o contraseña incorrectos.'), 401
        FAILURES.pop(key, None)
        session.clear()
        session['profile_id'] = user['id']
        session['profile_version'] = user['version']
        session['last_activity'] = time.time()
        return redirect(url_for('profile_manage' if user['admin'] else 'index'))

    @app.route('/profiles/logout', methods=['POST'])
    @app.route('/perfiles/salir', methods=['POST'])
    def profile_logout():
        session.clear()
        return redirect(url_for('profile_picker'))

    @app.route('/perfiles/sesion/actividad', methods=['POST'])
    def profile_session_touch():
        session['last_activity'] = time.time()
        return '', 204

    @app.route('/perfiles/contraseña', methods=['GET', 'POST'])
    def profile_password():
        message = None
        success = False
        if request.method == 'POST':
            user = profile()
            if not check_password_hash(user['password_hash'], request.form.get('current_password', '')):
                message = 'La contraseña actual no es correcta.'
            elif len(request.form.get('new_password', '')) < 12:
                message = 'La nueva contraseña debe tener al menos 12 caracteres.'
            elif request.form.get('confirm_password') is not None and request.form['new_password'] != request.form['confirm_password']:
                message = 'Las contraseñas nuevas no coinciden.'
            else:
                with closing(connect()) as db, db:
                    db.execute('UPDATE profiles SET password_hash=?, version=version+1 WHERE id=?',
                               (generate_password_hash(request.form['new_password']), user['id']))
                session['profile_version'] += 1
                message = 'Contraseña actualizada.'
                success = True
        return render_template('profile_password.html', message=message, success=success)

    @app.route('/profiles/manage', methods=['GET', 'POST'])
    @app.route('/perfiles/administrar', methods=['GET', 'POST'])
    def profile_manage():
        message = None
        if request.method == 'POST':
            action = request.form.get('action', 'create')
            if action == 'deactivate':
                target = request.form.get('target', type=int)
                if target == profile()['id']:
                    message = 'No puedes desactivar tu propio perfil.'
                else:
                    with closing(connect()) as db, db:
                        db.execute('UPDATE profiles SET active=0 WHERE id=? AND admin=0', (target,))
                    message = 'Perfil desactivado. Su archivo se conservó.'
            elif action == 'create':
                name = request.form.get('name', '').strip()
                password = request.form.get('password', '')
                if len(password) < 12 or not name or len(name) > 60:
                    message = 'Indica un nombre y una contraseña de al menos 12 caracteres.'
                else:
                    with closing(connect()) as db, db:
                        try:
                            cursor = db.execute('INSERT INTO profiles(name,password_hash) VALUES (?,?)', (name, generate_password_hash(password)))
                            identifier = cursor.lastrowid
                            initialize_private(identifier)
                        except sqlite3.IntegrityError:
                            message = 'Ese nombre ya existe.'
                    if message is None:
                        message = 'Perfil creado.'
            else:
                abort(400)
        return render_template('profile_manage.html', profiles=_users(), message=message)


def _users():
    with closing(connect()) as db, db:
        return db.execute('SELECT id, name, admin FROM profiles WHERE active=1 ORDER BY name').fetchall()


def initialize_private(identifier):
    from archive import initialize_database
    from archive_photos import init_db
    database = archive_path('/data', identifier) / 'index.db'
    initialize_database(database)
    with closing(sqlite3.connect(database)) as db, db:
        init_db(db)


def setup_admin():
    initialize()
    with closing(connect()) as db, db:
        if db.execute('SELECT 1 FROM profiles WHERE admin=1').fetchone():
            raise SystemExit('Ya existe un administrador.')
        name = input('Nombre del administrador: ').strip()
        password = getpass.getpass('Contraseña (mínimo 12 caracteres): ')
        if not name or len(password) < 12:
            raise SystemExit('Nombre obligatorio y contraseña de al menos 12 caracteres.')
        db.execute('INSERT INTO profiles(name,password_hash,admin) VALUES (?,?,1)', (name, generate_password_hash(password)))
    print('Administrador creado. Inicia sesión en /perfiles.')


if __name__ == '__main__' and sys.argv[1:] in (['crear-admin'], ['setup-admin']):
    setup_admin()
