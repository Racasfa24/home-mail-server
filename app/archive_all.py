"""Importa Gmail de todos los perfiles activos con token, uno por uno."""
import os
import sqlite3
import subprocess
import sys
from pathlib import Path


DATA = Path('/data')


def main():
    with sqlite3.connect(DATA / 'profiles.db') as db:
        identifiers = [row[0] for row in db.execute('SELECT id FROM profiles WHERE active=1 AND admin=0 ORDER BY id')]
    failures = []
    for identifier in identifiers:
        if not (DATA / 'profiles' / str(identifier) / 'token.json').is_file():
            print(f'Perfil {identifier}: Gmail aún no conectado, se omite.', flush=True)
            continue
        print(f'Perfil {identifier}: iniciando respaldo de Gmail.', flush=True)
        result = subprocess.run([sys.executable, 'archive.py'],
                                env={**os.environ, 'PROFILE_ID': str(identifier)}, check=False)
        if result.returncode:
            failures.append(identifier)
    if failures:
        raise SystemExit(f'Falló el respaldo de los perfiles: {failures}')


if __name__ == '__main__':
    main()
