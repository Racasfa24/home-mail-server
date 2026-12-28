from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    send_file,
    abort,
)
from mail_archive_ui import install_ui
from email import policy
from email.parser import BytesParser
from pathlib import Path
import os
import sqlite3
from werkzeug.middleware.proxy_fix import ProxyFix
from email.utils import parsedate_to_datetime
from photo_upload import import_uploaded_file
from profile_imports import install as install_imports
from profiles import archive_id, archive_path, install as install_profiles
os.umask(0o077)
app = Flask(__name__)
if os.environ.get('PROFILE_COOKIE_SECURE') == 'true':
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

# Takeout permite partes de 10 GB; el margen cubre el formulario multipart.
app.config["MAX_CONTENT_LENGTH"] = 11 * 1024 * 1024 * 1024

BASE_DIR = Path("/srv/mail-archive")


def current_db_path():
    return archive_path('/data') / 'index.db'


def get_db():

    connection = sqlite3.connect(current_db_path())
    connection.row_factory = sqlite3.Row

    return connection

def resolve_path(path):
    """
    Convierte rutas almacenadas en la BD del host
    a las rutas correspondientes dentro del container.
    """

    path = Path(path)

    old_mail = Path("/srv/mail-archive/mail")
    old_attachments = Path("/srv/mail-archive/attachments")
    old_photos = Path("/srv/mail-archive/photos")

    if path.is_relative_to(old_mail):
        return Path("/mail") / path.relative_to(old_mail)

    if path.is_relative_to(old_attachments):
        return Path("/attachments") / path.relative_to(old_attachments)

    if path.is_relative_to(old_photos):
        return Path("/photos") / path.relative_to(old_photos)

    return path

def get_message(gmail_id):

    connection = get_db()

    message = connection.execute(
        """
        SELECT *
        FROM messages
        WHERE gmail_id = ?
        """,
        (gmail_id,)
    ).fetchone()

    connection.close()

    return message


def get_attachments(gmail_id):

    connection = get_db()

    attachments = connection.execute(
        """
        SELECT *
        FROM attachments
        WHERE gmail_id = ?
        ORDER BY filename
        """,
        (gmail_id,)
    ).fetchall()

    connection.close()

    return attachments


@app.route("/")
def index():

    search = request.args.get(
        "search",
        ""
    ).strip()

    sort = request.args.get(
        "sort",
        "newest"
    )

    date_from = request.args.get(
        "date_from",
        ""
    )

    date_to = request.args.get(
        "date_to",
        ""
    )

    page = request.args.get(
        "page",
        1,
        type=int
    )

    if page < 1:
        page = 1

    per_page = 12

    connection = get_db()

    # --------------------------------
    # Obtener correos
    # --------------------------------

    if search:

        search_value = f"%{search}%"

        messages = connection.execute(
            """
            SELECT *
            FROM messages
            WHERE sender LIKE ?
               OR recipients LIKE ?
               OR subject LIKE ?
            """,
            (
                search_value,
                search_value,
                search_value
            )
        ).fetchall()

    else:

        messages = connection.execute(
            """
            SELECT *
            FROM messages
            """
        ).fetchall()

    connection.close()

    # --------------------------------
    # Convertir fechas
    # --------------------------------

    processed_messages = []

    for message in messages:

        try:

            parsed_date = parsedate_to_datetime(
                message["message_date"]
            )

            message_date = parsed_date.date()

        except Exception:

            message_date = None

        processed_messages.append(
            (
                message,
                message_date
            )
        )

    # --------------------------------
    # Filtro desde
    # --------------------------------

    if date_from:

        try:

            from_date = parsedate_to_datetime(
                date_from
            ).date()

        except Exception:

            from datetime import date

            from_date = date.fromisoformat(
                date_from
            )

        processed_messages = [
            item
            for item in processed_messages
            if item[1] is not None
            and item[1] >= from_date
        ]

    # --------------------------------
    # Filtro hasta
    # --------------------------------

    if date_to:

        try:

            from datetime import date

            to_date = date.fromisoformat(
                date_to
            )

        except Exception:

            to_date = None

        if to_date:

            processed_messages = [
                item
                for item in processed_messages
                if item[1] is not None
                and item[1] <= to_date
            ]

    # --------------------------------
    # Ordenamiento
    # --------------------------------

    if sort == "oldest":

        processed_messages.sort(
            key=lambda item: item[1] or __import__("datetime").date.min
        )

    else:

        sort = "newest"

        processed_messages.sort(
            key=lambda item: item[1] or __import__("datetime").date.min,
            reverse=True
        )

    # --------------------------------
    # Total después de filtros
    # --------------------------------

    total = len(processed_messages)

    total_pages = max(
        1,
        (total + per_page - 1) // per_page
    )

    if page > total_pages:

        page = total_pages

    # --------------------------------
    # Paginación
    # --------------------------------

    offset = (page - 1) * per_page

    page_messages = processed_messages[
        offset:offset + per_page
    ]

    messages = [
        item[0]
        for item in page_messages
    ]

    return render_template(
        "index.html",
        messages=messages,
        search=search,
        sort=sort,
        date_from=date_from,
        date_to=date_to,
        page=page,
        total_pages=total_pages,
        total=total
    )


@app.route("/email/<gmail_id>")
def email(gmail_id):

    message = get_message(gmail_id)

    if message is None:
        abort(404)

    eml_path = resolve_path(
        message["eml_path"]
    )

    if not eml_path.exists():
        abort(404)

    with open(
        eml_path,
        "rb"
    ) as file:

        mail = BytesParser(
            policy=policy.default
        ).parse(file)

    body_text = ""
    body_html = ""

    if mail.is_multipart():

        for part in mail.walk():

            content_type = part.get_content_type()

            if content_type == "text/plain":

                try:

                    body_text = part.get_content()

                except Exception:

                    pass

            elif content_type == "text/html":

                try:

                    body_html = part.get_content()

                except Exception:

                    pass

    else:

        content_type = mail.get_content_type()

        try:

            if content_type == "text/html":

                body_html = mail.get_content()

            else:

                body_text = mail.get_content()

        except Exception:

            pass

    attachments = get_attachments(
        gmail_id
    )

    return render_template(
        "email.html",
        message=message,
        body_text=body_text,
        body_html=body_html,
        attachments=attachments
    )


@app.route("/download/<gmail_id>")
def download_eml(gmail_id):

    message = get_message(
        gmail_id
    )

    if message is None:
        abort(404)

    eml_path = resolve_path(
        message["eml_path"]
    )

    if not eml_path.exists():
        abort(404)

    return send_file(
        eml_path,
        as_attachment=True,
        download_name=f"{gmail_id}.eml"
    )


@app.route("/attachment/<int:attachment_id>")
def attachment(attachment_id):

    connection = get_db()

    attachment_file = connection.execute(
        """
        SELECT *
        FROM attachments
        WHERE id = ?
        """,
        (attachment_id,)
    ).fetchone()

    connection.close()

    if attachment_file is None:
        abort(404)

    filepath = resolve_path(
        attachment_file["filepath"]
    )

    if not filepath.exists():
        abort(404)

    return send_file(
        filepath,
        download_name=attachment_file["filename"]
    )
@app.route("/photos")
def photos():
    page = request.args.get("page", 1, type=int)
    year = request.args.get("year", type=int)
    month = request.args.get("month", type=int)

    per_page = 12
    offset = (page - 1) * per_page

    conn = sqlite3.connect(current_db_path())
    conn.row_factory = sqlite3.Row

    conditions = []
    params = []

    if year:
        conditions.append(
            "CAST(substr(taken_at_local, 1, 4) AS INTEGER) = ?"
        )
        params.append(year)

    if month:
        conditions.append(
            "CAST(substr(taken_at_local, 6, 2) AS INTEGER) = ?"
        )
        params.append(month)

    where_clause = ""

    if conditions:
        where_clause = "WHERE " + " AND ".join(conditions)

    total = conn.execute(
        f"""
        SELECT COUNT(*)
        FROM photos
        {where_clause}
        """,
        params
    ).fetchone()[0]

    photos = conn.execute(
        f"""
        SELECT
            id,
            filename,
            filepath,
            mime_type,
            taken_at_local,
            favorite
        FROM photos
        {where_clause}
        ORDER BY taken_at_local DESC
        LIMIT ? OFFSET ?
        """,
        params + [per_page, offset]
    ).fetchall()

    years = conn.execute(
        """
        SELECT DISTINCT
            CAST(substr(taken_at_local, 1, 4) AS INTEGER) AS year
        FROM photos
        WHERE taken_at_local IS NOT NULL
        ORDER BY year DESC
        """
    ).fetchall()

    conn.close()

    total_pages = max(
        1,
        (total + per_page - 1) // per_page
    )

    return render_template(
        "photos.html",
        photos=photos,
        page=page,
        total_pages=total_pages,
        total=total,
        years=years,
        selected_year=year,
        selected_month=month
    )


@app.route("/photos/file/<int:photo_id>")
def photo_file(photo_id):
    conn = sqlite3.connect(current_db_path())
    conn.row_factory = sqlite3.Row

    photo = conn.execute(
        """
        SELECT filepath, mime_type
        FROM photos
        WHERE id = ?
        """,
        (photo_id,)
    ).fetchone()

    conn.close()

    if not photo:
        abort(404)

    filepath = resolve_path(photo["filepath"])

    if not filepath.exists():
        abort(404)

    return send_file(
        filepath,
        mimetype=photo["mime_type"],
        conditional=True
    )
@app.route("/photos/download/<int:photo_id>")
def photo_download(photo_id):
    conn = sqlite3.connect(current_db_path())
    conn.row_factory = sqlite3.Row

    photo = conn.execute(
        """
        SELECT filename, filepath, mime_type
        FROM photos
        WHERE id = ?
        """,
        (photo_id,)
    ).fetchone()

    conn.close()

    if not photo:
        abort(404)

    filepath = resolve_path(photo["filepath"])

    if not filepath.exists():
        abort(404)

    return send_file(
        filepath,
        mimetype=photo["mime_type"],
        as_attachment=True,
        download_name=photo["filename"]
    )
@app.route("/photos/thumbnail/<int:photo_id>")
def photo_thumbnail(photo_id):
    conn = sqlite3.connect(current_db_path())
    conn.row_factory = sqlite3.Row

    photo = conn.execute(
        """
        SELECT
            sha256,
            filepath,
            mime_type
        FROM photos
        WHERE id = ?
        """,
        (photo_id,)
    ).fetchone()

    conn.close()

    if not photo:
        abort(404)

    sha256 = photo["sha256"]

    thumbnail = (
        archive_path('/thumbnails')
        / sha256[:2]
        / f"{sha256}.webp"
    )

    if thumbnail.exists():
        return send_file(
            thumbnail,
            mimetype="image/webp",
            conditional=True,
            max_age=604800
        )

    filepath = resolve_path(
        photo["filepath"]
    )

    if not filepath.exists():
        abort(404)

    return send_file(
        filepath,
        mimetype=photo["mime_type"],
        conditional=True
    )
@app.route(
    "/upload",
    methods=["GET", "POST"]
)
def upload_photos():

    if request.method == "GET":
        return render_template(
            "upload.html"
        )

    files = request.files.getlist(
        "files"
    )

    if not files:
        flash(
            "No seleccionaste ningún archivo.",
            "error"
        )

        return redirect(
            url_for("upload_photos")
        )

    results = []

    for uploaded_file in files:

        if not uploaded_file.filename:
            continue

        try:
            result = import_uploaded_file(
                uploaded_file,
                db_path=current_db_path(),
                inbox_dir=archive_path('/photos-inbox'),
                photos_dir=archive_path('/photos'),
                thumbnails_dir=archive_path('/thumbnails'),
            )

            results.append(result)

        except Exception as exc:
            print(
                f"[UPLOAD ERROR] "
                f"{uploaded_file.filename}: "
                f"{exc}"
            )

            results.append({
                "status": "error",
                "message": (
                    f"No se pudo importar "
                    f"{uploaded_file.filename}."
                )
            })

    return render_template(
        "upload.html",
        results=results
    )


install_profiles(app)
install_imports(app)

install_ui(
    app,
    photo_database=current_db_path,
    photo_root=lambda: archive_path('/photos'),
    photo_db_prefix=lambda: BASE_DIR / 'photos' / 'profiles' / str(archive_id()),
)

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=8080,
        debug=False
    )
