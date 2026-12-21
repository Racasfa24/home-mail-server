import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from werkzeug.datastructures import FileStorage

from archive_photos import init_db
from photo_upload import import_uploaded_file


class PrivateUploadTest(unittest.TestCase):
    def test_same_photo_can_be_archived_by_two_profiles(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = io.BytesIO()
            Image.new('RGB', (8, 8), 'red').save(image, 'JPEG')
            for identifier in (1, 2):
                database = root / 'data/profiles' / str(identifier) / 'index.db'
                database.parent.mkdir(parents=True)
                with sqlite3.connect(database) as db:
                    init_db(db)
                result = import_uploaded_file(
                    FileStorage(io.BytesIO(image.getvalue()), filename='foto.jpg', content_type='image/jpeg'),
                    db_path=database,
                    inbox_dir=root / 'photos-inbox/profiles' / str(identifier),
                    photos_dir=root / 'photos/profiles' / str(identifier),
                    thumbnails_dir=root / 'thumbnails/profiles' / str(identifier),
                )
                self.assertEqual(result['status'], 'imported')
                with sqlite3.connect(database) as db:
                    path, digest = db.execute('SELECT filepath,sha256 FROM photos').fetchone()
                self.assertTrue(Path(path).is_relative_to(root / 'photos/profiles' / str(identifier)))
                self.assertTrue(Path(path).is_file())
                self.assertTrue((root / 'thumbnails/profiles' / str(identifier) / digest[:2] / f'{digest}.webp').is_file())


if __name__ == '__main__':
    unittest.main()
