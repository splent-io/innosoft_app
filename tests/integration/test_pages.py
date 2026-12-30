"""Pages the product changes, rendered by the real app in both languages."""

import io
from datetime import date, datetime

import pytest
from PIL import Image
from werkzeug.datastructures import FileStorage

from splent_io.splent_feature_auth.models import User
from splent_io.splent_feature_editions.models import Edition, EditionPhoto
from splent_io.splent_feature_events.models import Event
from splent_io.splent_feature_media.models import MediaItem
from splent_io.splent_feature_media.services import MediaService

from conftest import add, page

LOCALES = ("es", "en")


@pytest.mark.parametrize("locale", LOCALES)
def test_home_page(client, locale):
    response, html = page(client, "/", locale)
    assert response.status_code == 200
    assert f'lang="{locale}"' in html
    # Confetti once the countdown reaches zero; the script decides.
    assert "js/confetti.js" in html


@pytest.mark.parametrize("locale", LOCALES)
def test_unknown_page_is_a_404_page(client, locale):
    response, html = page(client, "/no-existe-qx", locale)
    assert response.status_code == 404
    assert "<html" in html


def edition(app, **extra):
    fields = dict(
        name="InnoSoft Days QX",
        slug="innosoft-days-qx",
        starts_on=date(2026, 11, 16),
        ends_on=date(2026, 11, 19),
        is_current=True,
        published=True,
    )
    fields.update(extra)
    return add(app, Edition(**fields))[0]


def event(edition_id, title, kind="talk", day=16, hour=10, room="A0.11"):
    return Event(
        title=title,
        slug=f"{title.lower().replace(' ', '-')}-{day}",
        kind=kind,
        room=room,
        edition_id=edition_id,
        starts_at=datetime(2026, 11, day, hour),
        ends_at=datetime(2026, 11, day, hour + 1),
    )


@pytest.mark.parametrize("locale", LOCALES)
def test_edition_programme_calendar_and_stands(app, client, locale):
    edition_id = edition(app)
    add(
        app,
        event(edition_id, "Charla QX"),
        event(edition_id, "Stand Empresa QX", kind="stand", day=16),
        event(edition_id, "Stand Empresa QX", kind="stand", day=18),
        event(edition_id, "Stands Innosoft QX", kind="stand", day=18),
    )
    response, html = page(client, "/editions/innosoft-days-qx", locale)
    assert response.status_code == 200
    assert "Charla QX" in html
    days, _, stands = html.partition('data-panel="stands"')
    # A stand open every day is listed once, in the stands section only.
    assert "Stand Empresa QX" not in days
    assert stands.count("<strong>Stand Empresa QX</strong>") == 1
    # Innosoft's own stands keep their slot in the day.
    assert "Stands Innosoft QX" in days and "Stands Innosoft QX" not in stands


def test_unpublished_edition_is_not_found(app, client):
    edition(app, published=False)
    response, _ = page(client, "/editions/innosoft-days-qx")
    assert response.status_code == 404


@pytest.mark.parametrize(
    "path, level",
    [
        ("/editions/innosoft-days-qx", 3),
        # /events has no h2 above the programme, so its days are h2.
        ("/events", 2),
    ],
)
def test_programme_headings_follow_the_page(app, client, path, level):
    edition_id = edition(app)
    add(app, event(edition_id, "Charla QX"))
    response, html = page(client, path)
    assert response.status_code == 200
    assert f'<h{level} id="calendar-day-1">' in html
    # The scroll region is labelled apart from its day's section.
    assert 'role="region" aria-label="Horario: ' in html


def at(app, monkeypatch, moment):
    """Render the homepage as if it were ``moment`` (farewell.py)."""
    monkeypatch.setitem(app.jinja_env.globals, "innosoft_local_now", lambda: moment)


@pytest.mark.parametrize("locale", LOCALES)
def test_home_carries_innonews_for_after_the_countdown(
    app, client, monkeypatch, locale
):
    # ends_on far ahead: the edition is not over, so the countdown is shown.
    edition_id = edition(app, ends_on=date(2099, 1, 1))
    add(app, event(edition_id, "Charla QX"))
    at(app, monkeypatch, datetime(2026, 11, 16, 9, 0))
    response, html = page(client, "/", locale)
    assert response.status_code == 200
    stage = html.partition('class="innonews-stage"')[2]
    assert 'class="countdown"' in stage
    # Hidden until innonews.js sees the countdown at zero.
    assert (
        '<section class="innonews" data-news aria-labelledby="innonews-title" hidden'
        in stage
    )
    # The thank-you waits, hidden, for the end of the last event.
    assert 'data-at="2026-11-16T11:00:00"' in stage
    assert 'aria-labelledby="innothanks-title" hidden' in stage
    assert '"starts": "2026-11-16T10:00:00"' in stage and "Charla QX" in stage
    # Its end, for "Happening now" once nothing is left to start.
    assert '"ends": "2026-11-16T11:00:00"' in stage
    live = {"es": "En curso", "en": "Happening now"}[locale]
    assert f'data-live="{live}"' in stage
    assert "css/innonews.css" in html and "js/innonews.js" in html
    upcoming = {"es": "Próximos eventos", "en": "Upcoming events"}[locale]
    assert upcoming in stage


@pytest.mark.parametrize("locale", LOCALES)
def test_home_thanks_after_the_closing_ceremony(app, client, monkeypatch, locale):
    edition_id = edition(app, ends_on=date(2099, 1, 1))
    add(
        app,
        event(edition_id, "Charla QX"),
        event(edition_id, "Clausura QX", day=19, hour=12),
    )
    media_id = add(
        app,
        MediaItem(
            filename="qx.jpg",
            url="/static/uploads/qx.jpg",
            thumbnail="qx.jpg",
            mime_type="image/jpeg",
            alt="Foto QX",
        ),
    )[0]
    add(app, EditionPhoto(edition_id=edition_id, media_id=media_id, kind="photo"))
    at(app, monkeypatch, datetime(2026, 11, 19, 13, 1))
    response, html = page(client, "/", locale)
    assert response.status_code == 200
    stage = html.partition('class="innonews-stage"')[2]
    # No countdown nor news: the thank-you, shown, with the edition's photos.
    assert 'class="countdown"' not in stage and "data-news" not in stage
    assert '<section class="innonews innothanks is-on" data-thanks' in stage
    thanks, team, photos = {
        "es": (
            "¡Muchas (inno)gracias!",
            "Con cariño: el equipo de InnoSoft Days QX",
            "Ver fotos",
        ),
        "en": (
            "Many (inno)thanks!",
            "With love, the InnoSoft Days QX team",
            "See the photos",
        ),
    }[locale]
    assert thanks in stage and team in stage
    assert 'class="innothanks__sticker">inno</span>' in stage
    assert "data-lightbox-gallery" in stage and 'alt="Foto QX"' in stage
    actions = html.partition('class="hero-actions"')[2].partition("</p>")[0]
    assert f'href="/editions/innosoft-days-qx#fotos">{photos}</a>' in actions
    assert 'href="/events"' not in actions


def test_innonews_is_on_the_homepage_only(app, client):
    edition(app, ends_on=date(2099, 1, 1))
    _, html = page(client, "/events")
    assert "js/innonews.js" not in html


@pytest.mark.parametrize("locale", LOCALES)
def test_event_detail_enhances_its_eventbrite_links(app, client, locale):
    edition_id = edition(app)
    activity = event(edition_id, "Inscripcion QX")
    activity.description = '<p>Actividad QX</p><a href="https://www.eventbrite.es/e/123?aff=qx">Entrada en Eventbrite</a>'
    add(app, activity)
    response, html = page(client, f"/events/{activity.slug}", locale)
    assert response.status_code == 200
    assert "js/eventbrite.js" in html and "css/eventbrite.css" in html
    assert '<template id="eventbrite-button-template">' in html
    assert 'class="eventbrite-button__logo"' in html
    assert (
        "<span>Inscríbete</span>" in html
        if locale == "es"
        else "<span>Register</span>" in html
    )
    assert 'href="https://www.eventbrite.es/e/123?aff=qx"' in html
    with app.app_context():
        assert (
            Event.query.filter_by(slug=activity.slug).one().description
            == activity.description
        )


def test_admin_layout_is_keyboard_and_screen_reader_friendly(app, client):
    add(app, User(email="admin@qx.invalid", password="clave-qx", role="admin"))
    response = client.post(
        "/login", data={"email": "admin@qx.invalid", "password": "clave-qx"}
    )
    assert response.status_code in (302, 303)
    response, html = page(client, "/admin")
    assert response.status_code == 200
    assert '<a class="skip-link" href="#contenido">' in html
    assert '<main class="content" id="contenido" tabindex="-1">' in html
    # Two navigations, each with its own name.
    assert '<nav id="sidebar" class="sidebar js-sidebar" aria-label="' in html
    assert 'topbar" aria-label="' in html
    # The sidebar toggle is a button, so the keyboard reaches it.
    assert '<button type="button" class="sidebar-toggle js-sidebar-toggle"' in html


def test_the_upload_form_takes_photos_into_an_edition(app, client):
    edition_id = edition(app)
    add(app, User(email="admin@qx.invalid", password="clave-qx", role="admin"))
    client.post("/login", data={"email": "admin@qx.invalid", "password": "clave-qx"})
    response, html = page(client, "/admin/media")
    assert response.status_code == 200
    assert 'action="/admin/media/upload-folder"' in html
    assert f'<option value="{edition_id}" selected>InnoSoft Days QX</option>' in html


def test_the_table_of_translations_creates_itself(app, client):
    """splent db:upgrade does not know the table: it is the product's."""
    from sqlalchemy import inspect

    from splent_framework.db import db

    from innosoft_app import content_i18n

    with app.app_context():
        content_i18n.ContentTranslation.__table__.drop(db.engine)
    content_i18n._table_ready = False
    edition(app)
    response, _ = page(client, "/editions/innosoft-days-qx", "en")
    assert response.status_code == 200
    with app.app_context():
        assert inspect(db.engine).has_table("content_translation")


def upload(app, name, **fields):
    data = io.BytesIO()
    Image.new("RGB", (3000, 2000), "red").save(data, "JPEG")
    data.seek(0)
    file = FileStorage(data, filename=name, content_type="image/jpeg")
    with app.app_context():
        return MediaService().save_upload(file, **fields).filename


def test_the_viewer_gets_a_screen_sized_copy_of_an_uploaded_photo(
    app, client, monkeypatch, tmp_path
):
    monkeypatch.setitem(app.config, "SPLENT_STORAGE_DIR", str(tmp_path))
    name = upload(app, "foto.jpg")
    response = client.get(f"/media/display/{name}")
    assert response.status_code == 200
    assert response.mimetype == "image/webp"
    with Image.open(io.BytesIO(response.data)) as copy:
        assert copy.size == (1600, 1067)


def test_a_restricted_photo_has_no_copy(app, client, monkeypatch, tmp_path):
    monkeypatch.setitem(app.config, "SPLENT_STORAGE_DIR", str(tmp_path))
    name = upload(app, "dni.jpg", access="restricted", owner_feature="team")
    assert name
    assert client.get(f"/media/display/{name}").status_code == 404


def test_without_a_copy_the_viewer_is_told_to_use_the_original(
    app, client, monkeypatch, tmp_path
):
    monkeypatch.setitem(app.config, "SPLENT_STORAGE_DIR", str(tmp_path))
    name = upload(app, "foto.jpg")
    # Something in the way of the copies' folder: it cannot be created.
    (tmp_path / "innosoft").write_text("")
    assert client.get(f"/media/display/{name}").status_code == 404
