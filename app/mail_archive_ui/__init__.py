"""Frontend Jinja para el visor de respaldos de Mail Archive."""
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

from flask import Blueprint, url_for
from jinja2 import ChoiceLoader, PackageLoader

from .photos import register_photo_views

from .photo_labels import MONTHS


def _date(value, full=False):
    if not value:
        return "Fecha sin registrar"
    if not isinstance(value, date):
        try:
            value = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
        except ValueError:
            try:
                value = parsedate_to_datetime(str(value))
            except (ValueError, TypeError, OverflowError):
                return str(value)
    month = MONTHS[value.month - 1]
    return f"{value.day} de {month} de {value.year}" if full else f"{value.day} {month[:3]}"


def _size(value):
    try:
        size = max(0, int(value))
    except (ValueError, TypeError):
        return ""
    if size < 1024:
        return f"{size} B"
    if size < 1024 ** 2:
        return f"{size / 1024:.0f} KB"
    if size < 1024 ** 3:
        return f"{size / 1024 ** 2:.1f} MB"
    return f"{size / 1024 ** 3:.1f} GB"


class _ReadableHTML(HTMLParser):
    blocked = {"head", "script", "style", "template"}
    blocks = {"p", "div", "br", "li", "tr", "blockquote", "section", "h1", "h2", "h3"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden_depth = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.blocked:
            self.hidden_depth += 1
        elif not self.hidden_depth and tag in self.blocks:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.blocked and self.hidden_depth:
            self.hidden_depth -= 1
        elif not self.hidden_depth and tag in self.blocks:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden_depth:
            self.parts.append(data)


def _plain(value):
    if not value:
        return ""
    parser = _ReadableHTML()
    parser.feed(str(value))
    parser.close()
    lines = (line.strip() for line in "".join(parser.parts).splitlines())
    return "\n".join(line for line in lines if line)

def install_ui(app, *, photo_database=None, photo_root=None, photo_db_prefix=None,
               photo_access=None):
    """Instala las vistas de lectura después de registrar las rutas actuales."""
    if "mail_archive_ui" in app.blueprints:
        raise RuntimeError("Mail Archive UI ya está instalado.")
    missing = {"index", "email", "download_eml", "attachment"} - app.view_functions.keys()
    if missing:
        raise ValueError("Faltan endpoints de Mail Archive: " + ", ".join(sorted(missing)))
    if (photo_database is None) != (photo_root is None):
        raise ValueError("Configura photo_database y photo_root juntos.")
    if photo_db_prefix is not None and photo_root is None:
        raise ValueError("photo_db_prefix requiere una raíz de fotos.")

    ui = Blueprint("mail_archive_ui", __name__, static_folder="static",
                   url_prefix="/mail-archive-ui")
    if photo_database is not None:
        register_photo_views(ui, photo_database, photo_root, photo_db_prefix)
        if photo_access is not None:
            # Conserva las reglas de acceso del servidor al añadir rutas de lectura.
            @ui.before_request
            def check_photo_access():
                from flask import request
                if request.endpoint != "mail_archive_ui.static":
                    return photo_access()

    if photo_database is not None:
        photo_endpoint = "mail_archive_ui.gallery"
    else:
        photo_endpoint = "photos" if "photos" in app.view_functions else None

    loaders = [PackageLoader(__name__, "templates")]
    if app.jinja_loader is not None:
        loaders.append(app.jinja_loader)
    app.jinja_loader = ChoiceLoader(loaders)
    app.jinja_env.filters.update(archive_date=_date, archive_size=_size, archive_plain=_plain)
    app.register_blueprint(ui)

    @app.context_processor
    def mail_archive_navigation():
        return {"archive_photos_url": url_for(photo_endpoint) if photo_endpoint else None}
