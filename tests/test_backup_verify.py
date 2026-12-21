import contextlib
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

from verificar_respaldo import verify


class BackupVerifyTest(unittest.TestCase):
    def test_detects_missing_referenced_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'data').mkdir()
            (root / 'credentials').mkdir()
            (root / 'credentials/token.json').write_text('token de prueba')
            for kind in ('mail', 'attachments', 'photos'):
                (root / kind).mkdir()
            with sqlite3.connect(root / 'data/index.db') as db:
                db.execute('CREATE TABLE messages(eml_path TEXT)')
                db.execute('CREATE TABLE attachments(filepath TEXT)')
                db.execute('CREATE TABLE photos(filepath TEXT)')
                db.execute("INSERT INTO messages VALUES ('/mail/correo.eml')")
            with self.assertRaisesRegex(ValueError, 'faltantes'):
                with contextlib.redirect_stdout(io.StringIO()):
                    verify(root)
            (root / 'mail/correo.eml').write_text('correo de prueba')
            with contextlib.redirect_stdout(io.StringIO()):
                verify(root)


if __name__ == '__main__':
    unittest.main()
