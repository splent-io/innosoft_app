"""Upload photos into a "folder" from the admin's media library.

A folder is an edition and an activity: the photos are attached to the
edition (edition_photo, as the edition's own photo screen does) and take the
activity as their title, which is what groups them in the gallery's stories
mode (stories.py). The media feature's upload takes one file and a title,
and attaching to an edition is another screen, so a day of photos meant
two steps per photo and the second was easy to forget.

- POST /admin/media/upload-folder, for the media admins (admin, staff):
  files, edition_id (optional), activity (optional), in_gallery. With
  "X-Requested-With: fetch", one file per request and a JSON answer:
  static/js/media_upload.js sends them one by one, so a batch never meets
  the request size limit (16 MB by default, a single camera photo fits).
  Without JavaScript the form posts every file at once.
- innosoft_upload_folders(), a template global for the form: the editions,
  the current one chosen by default, and each edition's activities so far.

templates/media/admin.html (the product's copy of the feature's screen)
renders the form.
"""

ROUTE = "/admin/media/upload-folder"
ENDPOINT = "innosoft_media_upload_folder"
# Same as splent_feature_media's MEDIA_ADMIN_ROLES.
ADMIN_ROLES = ("admin", "staff")


def folder_label(edition_name, activity):
    """How a folder is named in messages: "InnoSoft Days XIV · Opening"."""
    return " · ".join(part for part in (edition_name, activity) if part)


def activities_by_edition(rows):
    """``rows``: (edition_id, title) of the editions' photos. Returns
    {edition_id: [titles]}, each title once, sorted."""
    result = {}
    for edition_id, title in rows:
        title = (title or "").strip()
        if title:
            result.setdefault(edition_id, set()).add(title)
    return {
        edition_id: sorted(titles, key=str.casefold)
        for edition_id, titles in result.items()
    }


def upload_folders():
    from splent_io.splent_feature_editions.models import Edition, EditionPhoto
    from splent_io.splent_feature_media.models import MediaItem

    editions = Edition.query.order_by(Edition.number.desc(), Edition.id.desc()).all()
    rows = (
        EditionPhoto.query.join(MediaItem, MediaItem.id == EditionPhoto.media_id)
        .filter(EditionPhoto.kind == "photo")
        .with_entities(EditionPhoto.edition_id, MediaItem.title)
        .distinct()
        .all()
    )
    current = next((e.id for e in editions if e.is_current), None)
    return {
        "editions": [{"id": e.id, "name": e.name} for e in editions],
        "default_edition": current,
        # JSON object keys are strings; the script looks them up as such.
        "activities": {str(k): v for k, v in activities_by_edition(rows).items()},
    }


def upload_folder():
    from flask import flash, jsonify, redirect, request, url_for
    from flask_babel import gettext as _
    from splent_framework.services.service_locator import service_proxy
    from splent_io.splent_feature_editions.models import Edition

    media_service = service_proxy("MediaService")
    editions_service = service_proxy("EditionsService")

    files = [f for f in request.files.getlist("files") if f and f.filename]
    activity = (request.form.get("activity") or "").strip()[:255]
    in_gallery = bool(request.form.get("in_gallery"))
    edition_id = request.form.get("edition_id", type=int)
    edition = Edition.query.get(edition_id) if edition_id else None

    saved = []
    for file in files:
        item = media_service.save_upload(file, title=activity, in_gallery=in_gallery)
        if item is not None:
            saved.append(item.id)
    if edition is not None and saved:
        editions_service.attach_photos(edition, saved)

    folder = folder_label(edition.name if edition else "", activity)
    if request.headers.get("X-Requested-With") == "fetch":
        # One file of a batch; the script reports the batch. Its last request
        # says how the batch went, so the page it reloads shows the message.
        done = request.form.get("batch_done", type=int)
        failed = request.form.get("batch_failed", type=int) or 0
        if done is not None:
            _flash_batch(done + len(saved), failed + len(files) - len(saved), folder)
        return jsonify(saved=len(saved), failed=len(files) - len(saved)), (
            200 if saved else 400
        )

    if not files:
        flash(_("No file selected."), "warning")
    else:
        _flash_batch(len(saved), len(files) - len(saved), folder)
    return redirect(url_for("media.admin_index"))


def _flash_batch(saved, failed, folder):
    from flask import flash
    from flask_babel import ngettext

    if saved:
        if folder:
            flash(
                ngettext(
                    "%(num)d archivo subido a %(folder)s.",
                    "%(num)d archivos subidos a %(folder)s.",
                    saved,
                    folder=folder,
                ),
                "success",
            )
        else:
            flash(
                ngettext("%(num)d archivo subido.", "%(num)d archivos subidos.", saved),
                "success",
            )
    if failed:
        flash(
            ngettext(
                "%(num)d archivo no se pudo subir.",
                "%(num)d archivos no se pudieron subir.",
                failed,
            ),
            "danger",
        )


def register(app):
    from splent_framework.decorators.decorators import role_required

    app.add_url_rule(
        ROUTE, ENDPOINT, role_required(*ADMIN_ROLES)(upload_folder), methods=["POST"]
    )
    app.jinja_env.globals["innosoft_upload_folders"] = upload_folders
