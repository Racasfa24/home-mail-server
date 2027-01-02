import io
import os
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import profile_imports
import profiles
import archive_photos
import generate_thumbnails
from PIL import Image


class ProfileImportsTests(unittest.TestCase):
    def test_takeout_worker_imports_and_builds_private_thumbnail(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            inbox = root / 'photos-inbox/profiles/1'
            inbox.mkdir(parents=True)
            data = root / 'data/profiles/1/index.db'
            data.parent.mkdir(parents=True)
            with sqlite3.connect(root / 'data/profiles.db') as db:
                db.execute('CREATE TABLE profiles(id INTEGER, active INTEGER, admin INTEGER)')
                db.execute('INSERT INTO profiles VALUES (1, 1, 0)')
            picture = io.BytesIO()
            Image.new('RGB', (4, 4), 'red').save(picture, format='JPEG')
            takeout = inbox / 'takeout.zip'
            with ZipFile(takeout, 'w') as archive:
                archive.writestr('Google Photos/photo.jpg', picture.getvalue())
            with patch.object(profile_imports, 'INBOX', root / 'photos-inbox'), \
                 patch.object(profile_imports, 'job_file', side_effect=lambda i: root / 'data/profiles' / str(i) / 'job.json'), \
                 patch.multiple(archive_photos, ROOT=root, PROFILE_ID='1', ZIP_PATH=takeout,
                                DB_PATH=data, DEST_DIR=root / 'photos/profiles/1'), \
                 patch.multiple(generate_thumbnails, ROOT=root, PROFILE_ID='1', DB_PATH=data,
                                THUMBNAILS_DIR=root / 'thumbnails/profiles/1'), \
                 patch.dict(os.environ, {}, clear=False):
                profile_imports.run_worker(1, 'photos', 'test', str(takeout))
                self.assertEqual(profile_imports.read_job(1)['status'], 'done')
            self.assertFalse(takeout.exists())
            self.assertEqual(len(list((root / 'photos/profiles/1').rglob('*.jpg'))), 1)
            self.assertEqual(len(list((root / 'thumbnails/profiles/1').rglob('*.webp'))), 1)

    def test_job_is_queued_once_and_worker_rejects_other_profile_zip(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            outside = root / 'other.zip'
            outside.write_bytes(b'private')
            states = []
            with patch.object(profile_imports, 'job_file', side_effect=lambda i: root / str(i) / 'job.json'), \
                 patch.object(profile_imports, 'INBOX', root / 'inbox'), \
                 patch.object(profile_imports.subprocess, 'Popen') as process:
                self.assertTrue(profile_imports.start_job(1, 'mail'))
                self.assertFalse(profile_imports.start_job(1, 'mail'))
                process.assert_called_once()
                with patch.object(profile_imports, 'write_job', side_effect=lambda i, state: states.append(state.copy())), \
                     patch.dict(os.environ, {}, clear=False):
                    profile_imports.run_worker(1, 'photos', 'test', str(outside))
            self.assertTrue(outside.exists())
            self.assertEqual(states[-1]['status'], 'error')

    def test_only_admin_imports_to_selected_private_profile(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            data = root / 'data'
            inbox = root / 'photos-inbox'
            inbox.mkdir()
            with patch.multiple(profiles, DATA=data, PROFILE_DB=data / 'profiles.db',
                                SECRET_FILE=data / 'session.key'), \
                 patch.object(profile_imports, 'INBOX', inbox), \
                 patch.object(profile_imports, 'job_file', side_effect=lambda i: data / 'profiles' / str(i) / 'import-job.json'), \
                 patch.object(profile_imports, 'archive_path', side_effect=lambda base, i: (inbox if base == inbox else data) / 'profiles' / str(i)), \
                 patch.object(profile_imports, 'start_job', return_value=True) as start:
                profiles.initialize()
                with sqlite3.connect(profiles.PROFILE_DB) as db:
                    db.executemany('INSERT INTO profiles(name,password_hash,admin) VALUES (?,?,?)',
                                   [('Ana', 'test', 1), ('Luis', 'test', 0), ('Mara', 'test', 0)])
                (data / 'profiles/2').mkdir(parents=True)
                (data / 'profiles/2/token.json').write_text('token')
                import web
                client = web.app.test_client()
                with client.session_transaction() as session:
                    session.update(profile_id=1, profile_version=0, csrf='test-csrf', last_activity=time.time())
                self.assertEqual(client.get('/importar').status_code, 200)
                self.assertIn(b'Selecciona un perfil', client.get('/importar').data)
                self.assertIn(b'Gmail conectado', client.get('/importar?profile_id=2').data)
                disconnected = client.get('/importar?profile_id=3').data
                self.assertIn(b'Gmail a\xc3\xban no est\xc3\xa1 conectado', disconnected)
                self.assertNotIn(b'ssh -N', disconnected)
                self.assertNotIn(b'docker compose', disconnected)
                self.assertEqual(client.get('/importar?profile_id=1').status_code, 404)
                self.assertEqual(client.post('/importar/correos', data={'csrf': 'test-csrf'}).status_code, 400)
                self.assertEqual(client.post('/importar/fotos', data={'csrf': 'test-csrf', 'profile_id': 3, 'zip': (io.BytesIO(b'bad'), 'bad.zip')}).status_code, 400)
                self.assertEqual(list(inbox.rglob('*.zip')), [])
                buffer = io.BytesIO()
                with ZipFile(buffer, 'w') as archive:
                    archive.writestr('Takeout/Google Fotos/a.jpg', b'image')
                buffer.seek(0)
                response = client.post('/importar/fotos', data={'csrf': 'test-csrf', 'profile_id': 3, 'zip': (buffer, 'photos.zip')})
                self.assertEqual(response.status_code, 302)
                self.assertIn('profile_id=3', response.location)
                self.assertEqual(start.call_args.args[:2], (3, 'photos'))
                self.assertTrue(start.call_args.args[2].is_relative_to(inbox / 'profiles/3'))
                self.assertEqual(client.post('/importar/correos', data={'csrf': 'test-csrf', 'profile_id': 2}).status_code, 302)
                self.assertEqual(start.call_args.args, (2, 'mail'))
                with client.session_transaction() as session:
                    session.update(profile_id=2, profile_version=0)
                self.assertEqual(client.get('/importar?profile_id=2').status_code, 403)
                self.assertEqual(client.post('/importar/correos', data={'csrf': 'test-csrf', 'profile_id': 2}).status_code, 403)


if __name__ == '__main__':
    unittest.main()
