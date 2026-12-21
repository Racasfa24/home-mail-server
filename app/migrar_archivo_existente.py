"""Asigna el archivo anterior a un perfil normal sin borrar los originales."""
import argparse
import os
import shutil
import sqlite3
import tempfile
from pathlib import Path


def legacy_file(root, kind, stored):
    path = Path(stored)
    for prefix in (root / kind, Path('/srv/mail-archive') / kind, Path('/') / kind):
        try:
            relative = path.relative_to(prefix)
            if relative.parts and relative.parts[0] == 'profiles':
                raise ValueError('El archivo ya pertenece a un perfil')
            source = root / kind / relative
            if not source.is_file() or source.is_symlink():
                raise ValueError(f'No se encontró un archivo regular: {source}')
            return source, relative
        except ValueError as error:
            if str(error).startswith(('El archivo', 'No se encontró')):
                raise
    raise ValueError(f'Ruta fuera del archivo anterior: {path}')


def migrate(root, profile_id):
    root = Path(root).resolve()
    identifier = str(profile_id)
    profiles_db = root / 'data/profiles.db'
    old_db = root / 'data/index.db'
    new_dir = root / 'data/profiles' / identifier
    new_db = new_dir / 'index.db'
    token = root / 'credentials/token.json'
    if not all(path.is_file() for path in (profiles_db, old_db, new_db, token)):
        raise ValueError('Falta la base anterior, el perfil nuevo o el token de Gmail.')
    new_token = new_dir / 'token.json'
    if new_token.exists():
        raise ValueError('El perfil ya tiene un token de Gmail. No se sobrescribió.')
    with sqlite3.connect(profiles_db) as db:
        row = db.execute('SELECT admin,active FROM profiles WHERE id=?', (profile_id,)).fetchone()
        if row != (0, 1):
            raise ValueError('El destino debe ser un perfil normal activo.')
    with sqlite3.connect(new_db) as db:
        for table in ('messages', 'attachments', 'photos'):
            if db.execute(f'SELECT 1 FROM {table} LIMIT 1').fetchone():
                raise ValueError('El perfil ya contiene datos. No se sobrescribió.')

    os.umask(0o077)
    with tempfile.NamedTemporaryFile(dir=new_dir, prefix='migracion-', suffix='.db', delete=False) as file:
        staged = Path(file.name)
    try:
        with sqlite3.connect(old_db) as source, sqlite3.connect(staged) as target:
            source.backup(target)
            paths = []
            for table, column, kind in (
                ('messages', 'eml_path', 'mail'),
                ('attachments', 'filepath', 'attachments'),
                ('photos', 'filepath', 'photos'),
            ):
                rows = target.execute(f'SELECT rowid,{column} FROM {table}').fetchall()
                for rowid, stored in rows:
                    source_file, relative = legacy_file(root, kind, stored)
                    destination = root / kind / 'profiles' / identifier / relative
                    if destination.exists() and not os.path.samefile(source_file, destination):
                        raise ValueError(f'El destino ya contiene otro archivo: {destination}')
                    paths.append((source_file, destination))
                    # Las rutas de host se traducen al volumen Docker en web.py.
                    target.execute(f'UPDATE {table} SET {column}=? WHERE rowid=?',
                                   (str(destination), rowid))
            for (digest,) in target.execute('SELECT sha256 FROM photos'):
                source_file = root / 'thumbnails' / digest[:2] / f'{digest}.webp'
                if source_file.is_file():
                    destination = root / 'thumbnails/profiles' / identifier / digest[:2] / source_file.name
                    if destination.exists() and not os.path.samefile(source_file, destination):
                        raise ValueError(f'La miniatura ya existe con otro contenido: {destination}')
                    paths.append((source_file, destination))
            if target.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('La copia de la base no pasó integrity_check.')

        for source_file, destination in paths:
            destination.parent.mkdir(parents=True, exist_ok=True)
            if not destination.exists():
                os.link(source_file, destination)

        shutil.copy2(token, new_token)
        new_token.chmod(0o600)
        os.replace(staged, new_db)
        new_db.chmod(0o600)
        print(f'Migración completa al perfil {identifier}. Archivos enlazados: {len(paths)}.')
        print('Los originales siguen en las rutas anteriores. Verifica el perfil antes de retirarlos.')
    finally:
        staged.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile_id', type=int)
    parser.add_argument('--root', default='/srv/mail-archive')
    args = parser.parse_args()
    migrate(args.root, args.profile_id)
