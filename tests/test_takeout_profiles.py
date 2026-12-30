import contextlib
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from flask import Blueprint, Flask

import archive_photos
from mail_archive_ui.photos import register_photo_views


class TakeoutProfileTest(unittest.TestCase):
    def test_same_takeout_is_private_to_each_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'data/profiles').mkdir(parents=True)
            with sqlite3.connect(root / 'data/profiles.db') as db:
                db.execute('CREATE TABLE profiles(id INTEGER PRIMARY KEY, active INTEGER, admin INTEGER)')
                db.executemany('INSERT INTO profiles VALUES (?,1,0)', [(1,), (2,)])
            takeout = root / 'takeout.zip'
            with ZipFile(takeout, 'w') as zip_file:
                zip_file.writestr('Google Photos/foto.jpg', b'foto de prueba')
            archive_photos.ROOT = root
            archive_photos.ZIP_PATH = takeout
            for identifier in (1, 2):
                archive_photos.PROFILE_ID = str(identifier)
                archive_photos.DB_PATH = root / 'data/profiles' / str(identifier) / 'index.db'
                archive_photos.DB_PATH.parent.mkdir(parents=True)
                archive_photos.DEST_DIR = root / 'photos/profiles' / str(identifier)
                with contextlib.redirect_stdout(io.StringIO()):
                    archive_photos.main()
                with sqlite3.connect(archive_photos.DB_PATH) as db:
                    row = db.execute('SELECT id,filepath FROM photos').fetchone()
                    self.assertEqual(db.execute('SELECT count(*) FROM photos').fetchone()[0], 1)
                self.assertTrue(Path(row[1]).is_relative_to(archive_photos.DEST_DIR))
                app = Flask(__name__)
                ui = Blueprint('mail_archive_ui', __name__, url_prefix='/mail-archive-ui')
                register_photo_views(ui, archive_photos.DB_PATH, archive_photos.DEST_DIR,
                                     archive_photos.DEST_DIR)
                app.register_blueprint(ui)
                response = app.test_client().get(f'/mail-archive-ui/photos/{row[0]}/media')
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data, b'foto de prueba')
                response.close()


if __name__ == '__main__':
    unittest.main()
