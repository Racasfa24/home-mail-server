"""Genera propuestas SVG importables para la administración de perfiles."""

from html import escape
from pathlib import Path


OUT = Path(__file__).resolve().parent
C = {
    "plum": "#3A2A24",
    "rose": "#F2D5C6",
    "cream": "#FAF3E8",
    "blue": "#DFE6D4",
    "teal": "#A34332",
    "paper": "#FFFCF7",
    "line": "#D4CCC4",
    "soft": "#F6E3B5",
    "muted": "#6D5C52",
    "pink": "#F2D5C6",
    "pale_blue": "#DFE6D4",
}


def svg(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img" aria-label="Administración de perfiles">'
            f'<rect width="{w}" height="{h}" fill="{C["cream"]}"/>'
            + "".join(body) + "</svg>\n")


def rect(x, y, w, h, fill, r=0, stroke=None, sw=1):
    border = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"{border}/>'


def txt(x, y, value, size=16, color="plum", weight=400, family="Inter", anchor=None):
    align = f' text-anchor="{anchor}"' if anchor else ""
    return (f'<text x="{x}" y="{y}" font-family="{family}, sans-serif" font-size="{size}" '
            f'font-weight="{weight}" fill="{C.get(color, color)}"{align}>{escape(value)}</text>')


def line(x1, y1, x2, y2, color="line"):
    return f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{C.get(color, color)}" stroke-width="1"/>'


def button(x, y, w, label, kind="primary", h=46):
    fill, fg, border = {
        "primary": (C["teal"], C["paper"], None),
        "outline": (C["paper"], C["teal"], C["line"]),
        "quiet": (C["soft"], C["plum"], None),
    }[kind]
    return [rect(x, y, w, h, fill, 15, border), txt(x+w/2, y+h/2+5, label, 14, fg, 700, anchor="middle")]


def mark(x, y, s=42):
    return [rect(x, y, s, s, C["teal"], 15),
            f'<path d="M{x+12} {y+15}h{s-24}v{s-29}h-{s-24}z M{x+16} {y+22}h{s-32}" '
            f'fill="none" stroke="{C["paper"]}" stroke-width="2" stroke-linecap="round"/>']


def avatar(x, y, initials, fill=None, size=54):
    return [rect(x, y, size, size, fill or C["pink"], 17),
            txt(x+size/2, y+size/2+8, initials, 25, "plum", 750, anchor="middle")]


def desktop():
    b = [rect(0, 0, 248, 1000, C["paper"]), line(248, 0, 248, 1000)]
    b += mark(24, 28)
    b += [txt(76, 49, "Mail Archive", 18, weight=800, family="Manrope"),
          txt(76, 68, "Respaldo personal", 12, "muted"),
          txt(24, 128, "BIBLIOTECA", 11, "muted", 750),
          txt(48, 173, "Correos", 15, "teal", 650),
          txt(48, 223, "Importar", 15, "teal", 650),
          txt(48, 273, "Fotos", 15, "teal", 650),
          rect(20, 314, 208, 48, C["pink"], 15),
          txt(48, 344, "Administrar perfiles", 14, "plum", 750),
          txt(24, 422, "Administrador", 13, "teal", 750)]
    b += button(24, 445, 200, "Cambiar contraseña", "outline", 42)
    b += button(24, 496, 200, "Cambiar perfil", "outline", 42)
    b += [rect(24, 916, 200, 58, C["pink"], 17),
          txt(50, 941, "Archivo local", 13, "plum", 750),
          txt(50, 959, "Respaldo personal", 11, "muted")]

    b += [txt(296, 70, "Administrar perfiles", 34, "plum", 800, "Manrope"),
          txt(296, 99, "Controla el acceso de cada persona a su propio respaldo.", 15, "muted"),
          rect(296, 132, 1096, 104, C["pale_blue"], 22),
          txt(323, 169, "Un espacio privado para cada persona", 19, "plum", 750, "Manrope"),
          txt(323, 194, "Cada perfil abre únicamente sus correos y fotos con su contraseña.", 14, "teal"),
          rect(1194, 155, 172, 46, C["paper"], 15),
          txt(1280, 184, "3 perfiles activos", 13, "teal", 750, anchor="middle")]

    b += [rect(296, 262, 680, 626, C["paper"], 24, C["line"]),
          txt(324, 305, "Perfiles", 22, "plum", 800, "Manrope"),
          txt(324, 329, "Accesos de este servidor", 13, "muted")]
    rows = [
        (356, "A", "Administrador", "Administrador · ID 1", False),
        (470, "L", "Leonor", "Perfil privado · ID 2", True),
        (584, "R", "Rafael", "Perfil privado · ID 3", True),
    ]
    for y, initial, name, sub, removable in rows:
        b += [rect(316, y, 640, 96, C["paper"], 18, C["line"])]
        b += avatar(334, y+20, initial)
        b += [txt(404, y+42, name, 16, "plum", 750),
              txt(404, y+65, sub, 12, "muted")]
        if removable:
            b += button(824, y+25, 112, "Desactivar", "outline")
        else:
            b += [rect(831, y+29, 103, 37, C["pale_blue"], 12),
                  txt(882, y+53, "Protegido", 12, "teal", 700, anchor="middle")]
    b += [line(324, 710, 948, 710),
          txt(324, 750, "Antes de desactivar", 15, "plum", 750),
          txt(324, 775, "La acción retira el acceso del perfil. Su respaldo requiere", 13, "muted"),
          txt(324, 795, "un proceso separado para eliminar datos del servidor.", 13, "muted")]

    b += [rect(1000, 262, 392, 626, C["paper"], 24, C["line"]),
          txt(1028, 305, "Crear perfil", 22, "plum", 800, "Manrope"),
          txt(1028, 329, "Invita a otra persona a guardar su archivo.", 13, "muted"),
          txt(1028, 388, "Nombre", 14, "plum", 750),
          rect(1028, 400, 336, 52, C["paper"], 15, C["line"]),
          txt(1044, 432, "Ej. Marina", 14, "muted"),
          txt(1028, 489, "Contraseña", 14, "plum", 750),
          rect(1028, 501, 336, 52, C["paper"], 15, C["line"]),
          txt(1044, 533, "Mínimo 12 caracteres", 14, "muted"),
          txt(1028, 581, "La persona podrá cambiarla al entrar en su perfil.", 12, "muted")]
    b += button(1028, 625, 336, "Crear perfil")
    b += [rect(1028, 714, 336, 139, C["soft"], 18),
          txt(1048, 746, "Después de crearlo", 15, "plum", 750),
          txt(1048, 774, "1. Comparte el acceso de forma segura.", 12, "muted"),
          txt(1048, 798, "2. El perfil conecta su cuenta de Gmail.", 12, "muted"),
          txt(1048, 822, "3. Importa sus fotos desde su ZIP.", 12, "muted")]
    return svg(1440, 1000, b)


def mobile():
    b = [rect(0, 0, 390, 1120, C["cream"]),
         rect(0, 0, 390, 72, C["paper"]), line(0, 72, 390, 72)]
    b += mark(20, 15, 42)
    b += [txt(72, 41, "Mail Archive", 17, "plum", 800, "Manrope"),
          txt(20, 114, "Administrar perfiles", 28, "plum", 800, "Manrope"),
          txt(20, 140, "Un respaldo privado para cada persona.", 13, "muted"),
          rect(20, 164, 350, 70, C["pale_blue"], 18),
          txt(38, 193, "3 perfiles activos", 15, "plum", 750),
          txt(38, 215, "Cada uno protegido con contraseña", 12, "teal"),
          txt(20, 279, "Perfiles", 20, "plum", 800, "Manrope")]
    for y, initial, name, sub, removable in [
        (299, "A", "Administrador", "Administrador · ID 1", False),
        (399, "L", "Leonor", "Perfil privado · ID 2", True),
        (499, "R", "Rafael", "Perfil privado · ID 3", True),
    ]:
        b += [rect(20, y, 350, 86, C["paper"], 18, C["line"])]
        b += avatar(34, y+16, initial, size=52)
        b += [txt(99, y+36, name, 15, "plum", 750),
              txt(99, y+57, sub, 11, "muted")]
        if removable:
            b += [txt(346, y+48, "⋯", 23, "teal", 700, anchor="end")]
        else:
            b += [rect(288, y+28, 63, 30, C["pale_blue"], 10),
                  txt(319, y+48, "Admin", 11, "teal", 700, anchor="middle")]
    b += [rect(20, 621, 350, 455, C["paper"], 22, C["line"]),
          txt(40, 664, "Crear perfil", 20, "plum", 800, "Manrope"),
          txt(40, 689, "Agrega a otra persona a este servidor.", 12, "muted"),
          txt(40, 731, "Nombre", 13, "plum", 750),
          rect(40, 741, 310, 48, C["paper"], 14, C["line"]),
          txt(54, 771, "Ej. Marina", 13, "muted"),
          txt(40, 820, "Contraseña", 13, "plum", 750),
          rect(40, 830, 310, 48, C["paper"], 14, C["line"]),
          txt(54, 860, "Mínimo 12 caracteres", 13, "muted"),
          txt(40, 905, "Compártela únicamente con la persona", 12, "muted"),
          txt(40, 922, "que usará este perfil.", 12, "muted")]
    b += button(40, 951, 310, "Crear perfil", h=50)
    return svg(390, 1120, b)


def confirmation():
    b = [rect(0, 0, 680, 480, C["cream"]),
         rect(78, 55, 524, 355, C["paper"], 25, C["line"]),
         rect(108, 88, 52, 52, C["pink"], 17),
         txt(134, 122, "L", 25, "plum", 750, anchor="middle"),
         txt(108, 184, "¿Desactivar el perfil de Leonor?", 25, "plum", 800, "Manrope"),
         txt(108, 218, "Leonor ya no podrá entrar a su archivo con esta contraseña.", 14, "muted"),
         txt(108, 241, "Los correos y las fotos almacenados no se eliminan aquí.", 14, "muted"),
         rect(108, 270, 464, 58, C["pale_blue"], 15),
         txt(125, 293, "Esta acción afecta solo al acceso del perfil.", 13, "teal", 650),
         txt(125, 312, "Confirma antes de continuar.", 12, "muted")]
    b += button(300, 347, 120, "Cancelar", "outline")
    b += button(432, 347, 140, "Desactivar")
    return svg(680, 480, b)


for filename, content in {
    "administracion-escritorio.svg": desktop(),
    "administracion-movil.svg": mobile(),
    "confirmar-desactivacion.svg": confirmation(),
}.items():
    (OUT / filename).write_text(content, encoding="utf-8")
