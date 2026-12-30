"""content_i18n.py against the database: loading translations and the overlay."""

from flask import session

from splent_framework.db import db
from splent_io.splent_feature_about.models import AboutSection
from splent_io.splent_feature_survey.models import Survey, SurveyQuestion

from conftest import add, page
from innosoft_app.content_i18n import ContentTranslation, import_data

TITLE_ES, TITLE_EN = "Aviso de privacidad QX", "Privacy notice QX"
CONTENT_ES = "<p>Contenido sin traducir QX</p>"


def about(app):
    return add(
        app, AboutSection(slug="privacidad", title=TITLE_ES, content=CONTENT_ES)
    )[0]


def translate(app, data, locale="en"):
    with app.app_context():
        return import_data(locale, data)


def rows(app, **filters):
    with app.app_context():
        return [
            (r.entity, r.field, r.locale, r.value)
            for r in ContentTranslation.query.filter_by(**filters)
        ]


def read_page(app, path, locale="en", slug="privacidad"):
    """AboutSection as a request to ``path`` in ``locale`` would see it."""
    with app.test_request_context(path):
        session["locale"] = locale
        found = AboutSection.query.filter_by(slug=slug).one()
        return found.title, found.content


# ── import_data ──────────────────────────────────────────────────────────


def test_import_reports_loaded_against_file_and_skips_unknowns(app):
    about(app)
    report = translate(
        app,
        {
            "about": {
                "privacidad": {"title": TITLE_EN, "not_a_field": "x"},
                "no-existe": {"title": "Ghost"},
            },
            "not_an_entity": {"x": {"y": "z"}},
        },
    )
    assert report == {"about": (1, 2)}
    assert rows(app) == [("about", "title", "en", TITLE_EN)]


def test_import_twice_updates_instead_of_duplicating(app):
    about(app)
    translate(app, {"about": {"privacidad": {"title": "First"}}})
    translate(app, {"about": {"privacidad": {"title": TITLE_EN}}})
    assert rows(app) == [("about", "title", "en", TITLE_EN)]


def test_locales_are_kept_apart(app):
    about(app)
    translate(app, {"about": {"privacidad": {"title": TITLE_EN}}}, "en")
    translate(app, {"about": {"privacidad": {"title": "Avis QX"}}}, "fr")
    assert {r[2] for r in rows(app)} == {"en", "fr"}


# ── overlay ──────────────────────────────────────────────────────────────


def test_public_page_in_english_shows_the_translation(app, client):
    about(app)
    translate(app, {"about": {"privacidad": {"title": TITLE_EN}}})
    response, html = page(client, "/about", "en")
    assert response.status_code == 200
    assert TITLE_EN in html and TITLE_ES not in html


def test_untranslated_field_keeps_the_original(app, client):
    about(app)
    translate(app, {"about": {"privacidad": {"title": TITLE_EN}}})
    _, html = page(client, "/about", "en")
    assert "Contenido sin traducir QX" in html


def test_default_language_shows_the_original(app, client):
    about(app)
    translate(app, {"about": {"privacidad": {"title": TITLE_EN}}})
    _, html = page(client, "/about", "es")
    assert TITLE_ES in html and TITLE_EN not in html


def test_admin_always_reads_the_original(app):
    about(app)
    translate(app, {"about": {"privacidad": {"title": TITLE_EN}}})
    assert read_page(app, "/about")[0] == TITLE_EN
    assert read_page(app, "/admin/about")[0] == TITLE_ES


def test_saving_a_translated_item_never_stores_the_translation(app):
    """The overlay must not leak into the row: an admin form or any flush
    after a public read would otherwise overwrite the Spanish text."""
    about(app)
    translate(app, {"about": {"privacidad": {"title": TITLE_EN}}})
    with app.test_request_context("/about"):
        session["locale"] = "en"
        item = AboutSection.query.filter_by(slug="privacidad").one()
        assert item.title == TITLE_EN
        item.content = "<p>Editado</p>"
        db.session.commit()
    assert read_page(app, "/admin/about") == (TITLE_ES, "<p>Editado</p>")


def test_saving_after_a_refresh_never_stores_the_translation(app):
    """Same as above when the item is refreshed (expired attributes reloaded)
    rather than loaded: the overlay runs again through the refresh event."""
    about(app)
    translate(app, {"about": {"privacidad": {"title": TITLE_EN}}})
    with app.test_request_context("/about"):
        session["locale"] = "en"
        item = AboutSection.query.filter_by(slug="privacidad").one()
        db.session.expire(item, ["title"])
        assert item.title == TITLE_EN
        item.content = "<p>Editado</p>"
        db.session.commit()
    assert read_page(app, "/admin/about") == (TITLE_ES, "<p>Editado</p>")


def test_deleting_an_item_deletes_its_translations(app):
    about(app)
    translate(app, {"about": {"privacidad": {"title": TITLE_EN}}})
    with app.app_context():
        db.session.delete(AboutSection.query.filter_by(slug="privacidad").one())
        db.session.commit()
    assert rows(app) == []


def test_json_fields_round_trip(app):
    with app.app_context():
        survey = Survey(title="Encuesta", slug="calidad")
        db.session.add(survey)
        db.session.flush()
        db.session.add(
            SurveyQuestion(
                survey_id=survey.id,
                prompt="¿Qué tal?",
                order=1,
                options={"min_label": "Mal", "max_label": "Bien"},
            )
        )
        db.session.commit()
    english = {"min_label": "Bad", "max_label": "Good"}
    report = translate(
        app, {"question": {"calidad:1": {"prompt": "How was it?", "options": english}}}
    )
    assert report == {"question": (1, 1)}
    with app.test_request_context("/surveys/calidad"):
        session["locale"] = "en"
        question = SurveyQuestion.query.one()
        assert (question.prompt, question.options) == ("How was it?", english)
