"""Screen-sized copies of the gallery's photos, for the photo viewer.

The viewer (static/js/viewer.js) used to load each photo's original file
and preload the next one. The 2026 photos are camera JPEGs of about 1.5 MB
at 1920 px, so on a phone every swipe cost 1.5 MB or more. GET
/media/display/<file> answers a WebP copy of at most MAX_SIDE px on its
longest side, about 50 to 100 KB. The copy is made the first time someone
asks for it and kept in the product's own folder of the storage volume, so
it survives redeploys and older photos need no separate run.

- Only a public image of the media library gets a copy, looked up by its
  file name, so the route cannot make the server open any other file.
  Anything else is a 404, and the viewer then shows the original.
- The copy is made again when the original is newer, since a crop in the
  admin overwrites the original in place.
- The viewer's download button still gives the original.
"""

import logging
import os
import tempfile

from flask import abort, send_file

from splent_framework.storage import feature_storage

logger = logging.getLogger(__name__)

PREFIX = "/media/display/"
ROUTE = PREFIX + "<path:filename>"
ENDPOINT = "innosoft_media_display"
STORAGE = "innosoft"  # our folder in the storage, next to the features'
FOLDER = "display"
MAX_SIDE = 1600
QUALITY = 80
EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")


def display_name(filename: str) -> str | None:
    """The copy's file name, or None for a file that gets no copy."""
    if not filename or "/" in filename or "\\" in filename:
        return None
    if filename.startswith(".") or not filename.lower().endswith(EXTENSIONS):
        return None
    # The whole name, extension included: photo.jpg and photo.png are two
    # different files and must not share a copy.
    return f"{filename}.webp"


def is_stale(source: str, copy: str) -> bool:
    """True when the copy is missing or older than its original."""
    try:
        return os.path.getmtime(copy) < os.path.getmtime(source)
    except OSError:
        return True


def make_copy(source: str, copy: str, max_side: int = MAX_SIDE) -> None:
    """Write the WebP copy of ``source`` at ``copy``.

    Written to a temporary file and renamed, so two workers making the same
    copy at once never serve a half-written file.
    """
    from PIL import Image, ImageOps

    with Image.open(source) as original:
        icc_profile = original.info.get("icc_profile")
        # Turned upright: the EXIF orientation does not survive the resize.
        image = ImageOps.exif_transpose(original)
        image.thumbnail((max_side, max_side), Image.LANCZOS)
        if image.mode not in ("RGB", "RGBA"):
            transparent = "A" in image.getbands() or "transparency" in image.info
            image = image.convert("RGBA" if transparent else "RGB")
        options = {"quality": QUALITY, "method": 4}
        if icc_profile:
            options["icc_profile"] = icc_profile
        handle, temporary = tempfile.mkstemp(
            dir=os.path.dirname(copy), prefix=".", suffix=".tmp"
        )
        os.close(handle)
        try:
            image.save(temporary, "WEBP", **options)
            # mkstemp makes it private (0600); the other uploads are 0644.
            os.chmod(temporary, 0o644)
            os.replace(temporary, copy)
        except BaseException:
            if os.path.exists(temporary):
                os.unlink(temporary)
            raise


def _original(filename: str) -> str | None:
    """Where media keeps the public image ``filename``, or None."""
    from splent_io.splent_feature_media.models import MediaItem
    from splent_io.splent_feature_media.services import MediaService

    item = MediaItem.query.filter_by(filename=filename).first()
    if item is None or not item.is_public or not item.is_image:
        return None
    path = MediaService().file_path(item)
    return path if os.path.isfile(path) else None


def display(filename):
    name = display_name(filename)
    source = _original(filename) if name else None
    if source is None:
        abort(404)
    try:
        copy = os.path.join(feature_storage(STORAGE).ensure(FOLDER), name)
        if is_stale(source, copy):
            make_copy(source, copy)
    except Exception:
        logger.warning("No display copy of %s", filename, exc_info=True)
        abort(404)
    # Revalidated on every visit, like the thumbnails: the URL does not
    # change when the photo is cropped, so it must not be cached blindly.
    return send_file(copy, mimetype="image/webp", conditional=True)


def register(app):
    app.add_url_rule(ROUTE, ENDPOINT, display, methods=["GET"])
