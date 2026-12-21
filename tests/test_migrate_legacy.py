import sqlite3
import tempfile
import unittest
from pathlib import Path

from migrar_archivo_existente import migrate


class LegacyMigrationTest(unittest.TestCase):
    def test_assigns_legacy_archive_to_normal_profile_without_deleting_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'data/profiles/2').mkdir(parents=True)
            (root / 'credentials').mkdir()
            (root / 'credentials/token.json').write_text('token de prueba')
            with sqlite3.connect(root / 'data/profiles.db') as db:
                db.execute('CREATE TABLE profiles(id INTEGER, admin INTEGER, active INTEGER)')
                db.executemany('INSERT INTO profiles VALUES (?,?,1)', [(1, 1), (2, 0)])
            paths = {
                'mail': root / 'mail/2025/01/correo.eml',
                'attachments': root / 'attachments/2025/01/adjunto.txt',
                'photos': root / 'photos/2025/01/foto.jpg',
            }
            for path in paths.values():
                path.parent.mkdir(parents=True)
                path.write_bytes(path.name.encode())
            for name in ('data/index.db', 'data/profiles/2/index.db'):
                with sqlite3.connect(root / name) as db:
                    db.execute('CREATE TABLE messages(eml_path TEXT)')
                    db.execute('CREATE TABLE attachments(filepath TEXT)')
                    db.execute('CREATE TABLE photos(filepath TEXT,sha256 TEXT)')
                    if name == 'data/index.db':
                        db.execute('INSERT INTO messages VALUES (?)', ('/mail/2025/01/correo.eml',))
                        db.execute('INSERT INTO attachments VALUES (?)',
                                   ('/srv/mail-archive/attachments/2025/01/adjunto.txt',))
                        db.execute('INSERT INTO photos VALUES (?,?)',
                                   (str(paths['photos']), 'a' * 64))
            migrate(root, 2)
            with sqlite3.connect(root / 'data/profiles/2/index.db') as db:
                for table, column, kind in (
                    ('messages', 'eml_path', 'mail'),
                    ('attachments', 'filepath', 'attachments'),
                    ('photos', 'filepath', 'photos'),
                ):
                    migrated = Path(db.execute(f'SELECT {column} FROM {table}').fetchone()[0])
                    self.assertTrue(migrated.is_file())
                    self.assertTrue(migrated.is_relative_to(root / kind / 'profiles/2'))
                    self.assertTrue(paths[kind].is_file())
            self.assertEqual((root / 'data/profiles/2/token.json').read_text(), 'token de prueba')
            with self.assertRaises(ValueError):
                migrate(root, 2)


if __name__ == '__main__':
    unittest.main()
