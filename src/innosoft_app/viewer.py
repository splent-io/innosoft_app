"""Photo viewer for the public site, in place of the theme's lightbox.

The lightbox belongs to splent_feature_theme (assets/js/lightbox.js), pinned
in pyproject.toml, so the product does not edit it. static/js/viewer.js
takes over from outside: it catches the clicks on the same images before
the theme's listener does and replaces window.splentLightbox, the API the
media feature's gallery.js calls (slideshow button, infinite scroll).

- layout.head: static/css/viewer.css, and static/css/mosaic.css, the
  gallery's mosaic view redone (see the top of that file).
- layout.scripts: static/js/viewer.js, with the translated labels and the
  URLs of the gallery's stories (stories.py) and of the screen-sized
  copies of the photos (display.py) as data attributes. Deferred,
  after the features' scripts, so its window.splentLightbox is the one left
  standing. The admin layout renders this hook too; the script does
  nothing outside the public site.
"""

from flask import request, url_for
from flask_babel import gettext as _
from markupsafe import Markup, escape
from splent_framework.hooks.template_hooks import register_template_hook

from innosoft_app import display, stories


def stylesheet():
    links = []
    for name in ("viewer", "mosaic"):
        href = url_for("static", filename=f"css/{name}.css")
        links.append(f'<link rel="stylesheet" href="{escape(href)}">')
    return Markup("".join(links))


def labels():
    """data-* attribute -> text. viewer.js reads them as dataset keys
    (data-zoom-in -> zoomIn) and falls back to English without them."""
    return {
        "dialog": _("Visor de fotos"),
        "close": _("Cerrar"),
        "prev": _("Anterior"),
        "next": _("Siguiente"),
        "play": _("Iniciar presentación"),
        "pause": _("Pausar presentación"),
        "zoom-in": _("Ampliar"),
        "zoom-out": _("Reducir"),
        "fullscreen": _("Pantalla completa"),
        "exit-fullscreen": _("Salir de pantalla completa"),
        "download": _("Descargar"),
        "thumbs": _("Miniaturas"),
        "position": _("Foto {n} de {total}"),
    }


def script():
    src = url_for("static", filename="js/viewer.js")
    values = dict(
        labels(),
        **{
            "stories-url": url_for(stories.ENDPOINT),
            # Prefix of the screen-sized copies (display.py): the viewer
            # appends a photo's file name.
            "display-url": request.script_root + display.PREFIX,
        },
    )
    data = " ".join(f'data-{key}="{escape(value)}"' for key, value in values.items())
    return Markup(f'<script src="{escape(src)}" {data} defer></script>')


def register():
    register_template_hook("layout.head", stylesheet, order=1001)
    register_template_hook("layout.scripts", script, order=1001)
