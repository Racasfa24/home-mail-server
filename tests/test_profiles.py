import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from werkzeug.security import check_password_hash, generate_password_hash

import profiles


class ProfileAccessTest(unittest.TestCase):
    def test_private_profiles_and_media_access(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            profiles.DATA = root / 'data'
            profiles.PROFILE_DB = profiles.DATA / 'profiles.db'
            profiles.SECRET_FILE = profiles.DATA / 'session.key'
            import web
            web.archive_path = lambda base, identifier=None: profiles.archive_path(root / base.lstrip('/'), identifier)
            profiles.initialize()
            with profiles.connect() as db:
                for index, name in enumerate(('Ana', 'Beto')):
                    db.execute('INSERT INTO profiles(name,password_hash,admin) VALUES (?,?,1)',
                               (name, generate_password_hash('longpassword123')))
                    if index:
                        db.execute('UPDATE profiles SET admin=0 WHERE name=?', (name,))
            for identifier in (1, 2, None):
                directory = profiles.DATA if identifier is None else profiles.DATA / 'profiles' / str(identifier)
                directory.mkdir(parents=True, exist_ok=True)
                with sqlite3.connect(directory / 'index.db') as db:
                    db.execute('CREATE TABLE messages(gmail_id, sender, recipients, subject, message_date, size_bytes)')
                    db.execute('CREATE TABLE photos(id, filename, filepath, mime_type, taken_at_local, taken_at, creation_time, sha256)')
                    label = str(identifier) if identifier else 'shared'
                    db.execute('INSERT INTO messages VALUES (?,?,?,?,?,?)',
                               (label, 'x', 'y', 'mail-' + label, 'Mon, 01 Jan 2024 00:00:00 +0000', 10))
                    db.execute('INSERT INTO photos VALUES (?,?,?,?,?,?,?,?)',
                               (identifier or 99, label + '.jpg', '/photos/' + label + '.jpg', 'image/jpeg', '', '', '', label))
            client = web.app.test_client()
            with web.app.test_request_context():
                from flask import url_for
                self.assertEqual(url_for('profile_picker'), '/perfiles')
                self.assertEqual(url_for('profile_manage'), '/perfiles/administrar')
            self.assertEqual(client.get('/profiles').status_code, 200)
            picker = client.get('/perfiles')
            self.assertEqual(picker.status_code, 200)
            self.assertIn('¿Quién intenta revisar su respaldo?', picker.text)
            self.assertIn('<details class="profile-card" data-profile-id="1">', picker.text)
            self.assertEqual(client.get('/mail-archive-ui/photos/1/media').status_code, 401)
            client.get('/perfiles')
            with client.session_transaction() as session:
                token = session['csrf']
            failed = client.post('/perfiles/entrar', data={
                'csrf': token, 'profile_id': 1, 'password': 'incorrecta'})
            self.assertEqual(failed.status_code, 401)
            self.assertIn('data-profile-id="1" open', failed.text)
            login = client.post('/perfiles/entrar', data={
                'csrf': token, 'profile_id': 1, 'password': 'longpassword123'})
            self.assertEqual(login.status_code, 302)
            self.assertEqual(login.location, '/perfiles/administrar')
            self.assertEqual(client.get('/').status_code, 403)
            self.assertEqual(client.get('/mail-archive-ui/photos').status_code, 403)
            self.assertEqual(client.get('/mail-archive-ui/photos/1/media').status_code, 403)
            self.assertEqual(client.get('/upload').status_code, 403)
            manage = client.get('/perfiles/administrar')
            self.assertIn('Un espacio privado para cada persona', manage.text)
            self.assertIn('data-section="manage"', manage.text)
            self.assertIn('id="profile-deactivate-dialog"', manage.text)
            self.assertNotIn('href="/" data-ui-nav', manage.text)
            with client.session_transaction() as session:
                admin_token = session['csrf']
            with patch.object(profiles, 'initialize_private'):
                created = client.post('/perfiles/administrar', data={'csrf': admin_token,
                    'action': 'create', 'name': 'Carla', 'password': 'anotherlongpassword123'})
            self.assertIn('Perfil creado.', created.text)
            with profiles.connect() as db:
                stored = db.execute('SELECT password_hash FROM profiles WHERE name=?', ('Carla',)).fetchone()[0]
            self.assertNotEqual(stored, 'anotherlongpassword123')
            self.assertTrue(check_password_hash(stored, 'anotherlongpassword123'))
            self.assertEqual(client.get('/importar').status_code, 200)
            with client.session_transaction() as session:
                token = session['csrf']
                session['archive'] = 'shared'
            self.assertEqual(client.get('/').status_code, 403)
            self.assertEqual(client.post('/perfiles/administrar', data={'csrf': token, 'action': 'reset',
                'target': 2, 'password': 'anotherlongpassword123'}).status_code, 400)
            mismatch = client.post('/perfiles/contraseña', data={'csrf': token,
                'current_password': 'longpassword123', 'new_password': 'anotherlongpassword123',
                'confirm_password': 'differentlongpassword123'})
            self.assertIn('Las contraseñas nuevas no coinciden.', mismatch.text)
            changed = client.post('/perfiles/contraseña', data={'csrf': token,
                'current_password': 'longpassword123', 'new_password': 'anotherlongpassword123',
                'confirm_password': 'anotherlongpassword123'})
            self.assertEqual(changed.status_code, 200)
            self.assertEqual(client.get('/').status_code, 403)
            self.assertEqual(client.post('/perfiles/cambiar-archivo', data={'csrf': token,
                'archive': 'shared'}).status_code, 403)
            with client.session_transaction() as session:
                token = session['csrf']
            client.post('/perfiles/salir', data={'csrf': token})
            self.assertEqual(client.get('/').location, '/perfiles')
            self.assertEqual(client.get('/perfiles/administrar').location, '/perfiles')
            self.assertEqual(client.get('/photos/thumbnail/99').status_code, 401)
            client.get('/perfiles')
            with client.session_transaction() as session:
                token = session['csrf']
            client.post('/perfiles/entrar', data={'csrf': token, 'profile_id': 2, 'password': 'longpassword123'})
            self.assertNotIn('mail-1', client.get('/').text)
            self.assertIn('mail-2', client.get('/').text)
            self.assertNotIn('href="/importar"', client.get('/').text)
            self.assertEqual(client.get('/mail-archive-ui/photos/1/media').status_code, 404)
            self.assertEqual(client.get('/perfiles/administrar').status_code, 403)
            self.assertEqual(client.get('/importar').status_code, 403)
            self.assertEqual(client.get('/upload').status_code, 403)
            with client.session_transaction() as session:
                token = session['csrf']
            self.assertEqual(client.post('/importar/correos', data={'csrf': token, 'profile_id': 2}).status_code, 403)
            with client.session_transaction() as session:
                session['last_activity'] = time.time() - profiles.IDLE_SECONDS - 1
            self.assertEqual(client.post('/perfiles/sesion/actividad', data={'csrf': token}).status_code, 204)
            self.assertEqual(client.get('/').status_code, 200)
            with client.session_transaction() as session:
                session['last_activity'] = time.time() - profiles.IDLE_SECONDS - profiles.SESSION_GRACE_SECONDS - 1
            self.assertEqual(client.get('/').location, '/perfiles')
            self.assertEqual(client.get('/mail-archive-ui/photos/1/media').status_code, 401)
            self.assertEqual(client.post('/perfiles/sesion/actividad', data={'csrf': token}).status_code, 401)


if __name__ == '__main__':
    unittest.main()
