"""Galería de solo lectura sobre el índice SQLite de imágenes importadas."""
from contextlib import closing
from datetime import date
from pathlib import Path
import mimetypes
import sqlite3

from flask import abort, current_app, render_template, request, send_file

from .photo_labels import month_label

IMAGE_TYPES = {
    "image/jpeg", "image/png", "image/webp", "image/gif", "image/avif",
    "image/bmp", "image/x-ms-bmp", "image/heic", "image/heif", "image/tiff",
}
WEB_TYPES = IMAGE_TYPES - {"image/heic", "image/heif", "image/tiff"}
PAGE_SIZE = 12

INDEX = """
    SELECT id, filename, filepath, mime_type,
           COALESCE(NULLIF(taken_at_local, ''), NULLIF(taken_at, ''),
                    NULLIF(creation_time, ''), '') AS captured
      FROM photos
     WHERE lower(coalesce(mime_type, '')) IN ({formats})
        OR ((mime_type IS NULL OR mime_type = '') AND (
             lower(filename) GLOB '*.jpg' OR lower(filename) GLOB '*.jpeg'
             OR lower(filename) GLOB '*.png' OR lower(filename) GLOB '*.webp'
             OR lower(filename) GLOB '*.gif' OR lower(filename) GLOB '*.avif'
             OR lower(filename) GLOB '*.heic' OR lower(filename) GLOB '*.heif'
             OR lower(filename) GLOB '*.tiff' OR lower(filename) GLOB '*.tif'
             OR lower(filename) GLOB '*.bmp'
        ))
""".format(formats=", ".join("?" for _ in IMAGE_TYPES))
FORMATS = tuple(sorted(IMAGE_TYPES))


def _options():
    sort = "oldest" if request.args.get("sort") == "oldest" else "newest"
    page = max(1, request.args.get("page", 1, type=int))
    return sort, page


def _order(sort):
    direction = "ASC" if sort == "oldest" else "DESC"
    return f"(captured = '') ASC, captured {direction}, id {direction}"


def _photo(row):
    item = dict(row)
    mime = mimetypes.guess_type(item["filename"] or "")[0]
    item["preview"] = mime in WEB_TYPES
    try:
        item["day"] = date.fromisoformat(item["captured"][:10])
    except (TypeError, ValueError):
        item["day"] = None
    item["title"] = Path(item["filename"] or "").stem or "Foto sin nombre"
    return item


def register_photo_views(blueprint, database, root, db_prefix):
    database_path = database if callable(database) else lambda: database
    root_path = root if callable(root) else lambda: root
    prefix_path = db_prefix if callable(db_prefix) else lambda: db_prefix

    def connect():
        connection = sqlite3.connect(Path(database_path()).resolve().as_uri() + '?mode=ro', uri=True)
        connection.row_factory = sqlite3.Row
        return closing(connection)

    def media_path(stored):
        if not stored:
            abort(404)
        path = Path(stored)
        photo_db_prefix = prefix_path()
        if photo_db_prefix is not None and path.is_absolute():
            try:
                path = path.relative_to(Path(photo_db_prefix))
            except ValueError:
                pass
        try:
            photo_root = Path(root_path()).resolve()
            path = (photo_root / path).resolve(strict=True)
            path.relative_to(photo_root)
        except (OSError, ValueError, RuntimeError):
            abort(404)
        if not path.is_file():
            abort(404)
        return path

    @blueprint.errorhandler(404)
    @blueprint.errorhandler(503)
    def gallery_error(error):
        if request.endpoint == "mail_archive_ui.photo_media":
            return "", error.code
        return render_template("archive_photo_error.html", code=error.code), error.code

    @blueprint.route("/photos")
    def gallery():
        sort, page = _options()
        try:
            with connect() as db:
                total = db.execute(f"SELECT count(*) FROM ({INDEX})", FORMATS).fetchone()[0]
                total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
                page = min(page, total_pages)
                rows = db.execute(
                    f"SELECT * FROM ({INDEX}) ORDER BY {_order(sort)} LIMIT ? OFFSET ?",
                    (*FORMATS, PAGE_SIZE, (page - 1) * PAGE_SIZE),
                ).fetchall()
        except sqlite3.Error:
            current_app.logger.exception("No se pudo consultar el índice de fotos")
            abort(503)
        groups = {}
        for row in rows:
            photo = _photo(row)
            day = photo["day"]
            key = (day.year, day.month) if day else None
            if key not in groups:
                groups[key] = {"label": month_label(day), "items": []}
            groups[key]["items"].append(photo)
        return render_template(
            "archive_gallery.html", groups=groups.values(), sort=sort,
            page=page, total_pages=total_pages, total=total,
        )

    @blueprint.route("/photos/<int:photo_id>")
    def photo_view(photo_id):
        sort, page = _options()
        order = _order(sort)
        try:
            with connect() as db:
                row = db.execute(
                    f"""WITH ordered AS (
                      SELECT *, lag(id) OVER photos_order AS previous_id,
                        lead(id) OVER photos_order AS next_id,
                        row_number() OVER photos_order AS position, count(*) OVER () AS total
                      FROM ({INDEX}) WINDOW photos_order AS (ORDER BY {order})
                    ) SELECT * FROM ordered WHERE id = ?""",
                    (*FORMATS, photo_id),
                ).fetchone()
        except sqlite3.Error:
            current_app.logger.exception("No se pudo abrir una foto del índice")
            abort(503)
        if row is None:
            abort(404)
        return render_template("archive_photo.html", photo=_photo(row), sort=sort, page=page)

    @blueprint.route("/photos/<int:photo_id>/media")
    def photo_media(photo_id):
        try:
            with connect() as db:
                row = db.execute(
                    f"SELECT * FROM ({INDEX}) WHERE id = ?", (*FORMATS, photo_id),
                ).fetchone()
        except sqlite3.Error:
            current_app.logger.exception("No se pudo servir una foto del índice")
            abort(503)
        if row is None:
            abort(404)
        path = media_path(row["filepath"])
        mime = mimetypes.guess_type(path.name)[0]
        download = request.args.get("download") == "1"
        if not download and mime not in WEB_TYPES:
            abort(404)
        response = send_file(
            path, mimetype=mime if mime in WEB_TYPES else "application/octet-stream",
            as_attachment=download, download_name=Path(row["filename"] or path.name).name,
            conditional=True,
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response
