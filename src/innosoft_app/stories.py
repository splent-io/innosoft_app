"""The gallery's photos grouped for the slideshow (stories) mode of the viewer.

The public gallery (/media) loads its photos a page at a time, so the browser
never knows how many photos an activity has. GET /media/stories.json gives the
whole gallery at once, grouped the way the stories mode plays it: by edition
(edition_photo, what each edition's admin attached), newest edition first, and
inside an edition by activity, in the order the photos were uploaded (oldest
first, the reverse of the gallery), so the activities play in the order they
happened and the highlights uploaded first open the edition. The activity is the photo's title: the import
of the 2025 galleries titled every photo "<activity> (<day>)" (see
migration/README.md). The alt text stays free to describe each photo: it is
the caption, not the activity, unless the photo has no title. Photos whose title no other photo of the edition shares
go together in one group named after the edition alone; photos in no edition
go last.

static/js/viewer.js fetches it when the stories mode starts on /media; on
other pages (an edition's gallery, the homepage) it groups what the page shows.
The gallery's own order (newest first) does not change.

It follows the gallery's settings: no public gallery, no JSON either.
"""

ROUTE = "/media/stories.json"
ENDPOINT = "innosoft_media_stories"


def group_stories(photos):
    """``photos``: dicts in gallery order with ``src``, ``thumb``, ``caption``,
    ``activity`` (falls back to ``caption``), ``edition`` (name, "" for
    none) and ``number`` (the edition's ordinal, None for none). Returns the groups in playing order, each with
    ``edition``, ``activity`` ("" for an edition's loose photos) and
    ``items`` (``src``, ``thumb``, ``caption``)."""
    editions = {}
    for photo in photos:
        editions.setdefault(
            (photo.get("edition") or "", photo.get("number")), []
        ).append(photo)
    # Newest edition first, photos in no edition last.
    order = sorted(editions, key=lambda key: (not key[0], -(key[1] or 0)))

    groups = []
    for edition, number in order:
        by_caption = {}
        for photo in reversed(editions[(edition, number)]):
            activity = photo.get("activity") or photo.get("caption") or ""
            by_caption.setdefault(activity, []).append(photo)
        loose = []
        loose_at = None
        edition_groups = []
        for caption, items in by_caption.items():
            if caption and len(items) > 1:
                edition_groups.append(
                    {"edition": edition, "activity": caption, "items": items}
                )
            else:
                # Where the first loose photo was, so the edition's order holds.
                if loose_at is None:
                    loose_at = len(edition_groups)
                loose.extend(items)
        if loose:
            edition_groups.insert(
                loose_at, {"edition": edition, "activity": "", "items": loose}
            )
        groups.extend(edition_groups)

    for group in groups:
        group["items"] = [
            {
                "src": p["src"],
                "thumb": p.get("thumb") or p["src"],
                "caption": p.get("caption") or "",
            }
            for p in group["items"]
        ]
    return groups


def _gallery_photos():
    """The public gallery's images in its order, with the edition of each."""
    from splent_io.splent_feature_media.models import MediaItem

    query = (
        MediaItem.query.filter_by(access="public", in_gallery=True)
        .filter(MediaItem.mime_type.like("image/%"))
        .order_by(MediaItem.uploaded_at.desc(), MediaItem.id.desc())
    )
    editions = {}
    try:
        from splent_io.splent_feature_editions.models import Edition, EditionPhoto

        rows = (
            EditionPhoto.query.join(Edition, Edition.id == EditionPhoto.edition_id)
            .filter(EditionPhoto.kind == "photo", Edition.published.is_(True))
            .with_entities(EditionPhoto.media_id, Edition.name, Edition.number)
            .order_by(Edition.number.desc())
            .all()
        )
        for media_id, name, number in rows:
            # A photo in two editions plays in the newest.
            editions.setdefault(media_id, (name, number))
    except ImportError:
        pass

    photos = []
    for item in query.all():
        name, number = editions.get(item.id, ("", None))
        photos.append(
            {
                "src": item.url,
                "thumb": item.thumbnail_url,
                "caption": item.alt or item.title or "",
                "activity": item.title or item.alt or "",
                "edition": name,
                "number": number,
            }
        )
    return photos


def stories_json():
    from flask import abort, jsonify
    from splent_framework.settings.settings_schema import get_config

    if not get_config("media").get("public_gallery", True):
        abort(404)
    response = jsonify(groups=group_stories(_gallery_photos()))
    response.headers["Cache-Control"] = "public, max-age=300"
    return response


def register(app):
    app.add_url_rule(ROUTE, ENDPOINT, stories_json, methods=["GET"])
