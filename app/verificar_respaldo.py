"""Comprueba el índice SQLite y los archivos referidos en una copia local."""
import argparse
import sqlite3
from pathlib import Path


def verify(root):
    root = Path(root)
    database = root / 'data/index.db'
    if not database.is_file() or not (root / 'credentials/token.json').is_file():
        raise ValueError('Falta la base de datos o el token de Gmail en el respaldo.')
    missing = {}
    with sqlite3.connect(f'file:{database}?mode=ro', uri=True) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('La base de datos no pasó integrity_check.')
        for table, column, kind in (
            ('messages', 'eml_path', 'mail'),
            ('attachments', 'filepath', 'attachments'),
            ('photos', 'filepath', 'photos'),
        ):
            absent = 0
            total = 0
            for (stored,) in db.execute(f'SELECT {column} FROM {table}'):
                path = Path(stored)
                for prefix in (Path('/srv/mail-archive') / kind, Path('/') / kind):
                    try:
                        relative = path.relative_to(prefix)
                        break
                    except ValueError:
                        continue
                else:
                    absent += 1
                    total += 1
                    continue
                if not (root / kind / relative).is_file():
                    absent += 1
                total += 1
            missing[table] = absent
            print(f'{table}: {total} registros, {absent} archivos faltantes')
    if any(missing.values()):
        raise ValueError('El respaldo tiene archivos faltantes. No migres todavía.')
    print('Respaldo verificado.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directorio')
    verify(parser.parse_args().directorio)
