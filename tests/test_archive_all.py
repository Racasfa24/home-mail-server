import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import archive_all


class ArchiveAllTest(unittest.TestCase):
    def test_imports_only_active_profiles_with_tokens(self):
        with tempfile.TemporaryDirectory() as directory:
            archive_all.DATA = Path(directory)
            with sqlite3.connect(archive_all.DATA / 'profiles.db') as db:
                db.execute('CREATE TABLE profiles(id INTEGER, active INTEGER, admin INTEGER)')
                db.executemany('INSERT INTO profiles VALUES (?,?,?)', [(1, 1, 1), (2, 1, 0), (3, 0, 0)])
            for identifier in (1, 2):
                token = archive_all.DATA / 'profiles' / str(identifier) / 'token.json'
                token.parent.mkdir(parents=True)
                token.write_text('prueba')
            with patch.object(archive_all.subprocess, 'run') as run:
                run.return_value.returncode = 0
                archive_all.main()
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.kwargs['env']['PROFILE_ID'], '2')

    def test_continues_after_one_profile_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            archive_all.DATA = Path(directory)
            with sqlite3.connect(archive_all.DATA / 'profiles.db') as db:
                db.execute('CREATE TABLE profiles(id INTEGER, active INTEGER, admin INTEGER)')
                db.executemany('INSERT INTO profiles VALUES (?,1,0)', [(1,), (2,)])
            for identifier in (1, 2):
                token = archive_all.DATA / 'profiles' / str(identifier) / 'token.json'
                token.parent.mkdir(parents=True)
                token.write_text('prueba')
            with patch.object(archive_all.subprocess, 'run') as run:
                run.side_effect = [SimpleNamespace(returncode=1), SimpleNamespace(returncode=0)]
                with self.assertRaises(SystemExit):
                    archive_all.main()
            self.assertEqual(run.call_count, 2)


if __name__ == '__main__':
    unittest.main()
