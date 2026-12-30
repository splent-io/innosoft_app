"""Translations as the running app serves them, with every feature catalog loaded."""

import re
from pathlib import Path

from babel.messages.pofile import read_po
from flask import session
from flask_babel import gettext, get_translations

from splent_io.splent_feature_team.models import Role

from innosoft_app import seeders
from innosoft_app.content_i18n import import_bundled

PRODUCT = Path(seeders.__file__).parent
MSGID = re.compile(r"""\b_\(\s*(['"])(.+?)\1\s*[,)]""")

#: English msgids of the product's templates that no catalog translates into
#: Spanish yet. Remove an entry once it is translated (the test says so).
KNOWN_UNTRANSLATED_ES: set[str] = set()
SAME_IN_BOTH = {"Stands", "No", "min"}


def template_msgids():
    return {
        match.group(2).replace("\\'", "'")
        for path in (PRODUCT / "templates").rglob("*.html")
        for match in MSGID.finditer(path.read_text(encoding="utf-8"))
    }


def product_catalog(locale):
    """{msgid: msgstr}; a plural message is keyed by its (singular, plural)
    and read as its singular form."""
    with open(
        PRODUCT / f"translations/{locale}/LC_MESSAGES/messages.po", "rb"
    ) as handle:
        return {
            (m.id if isinstance(m.id, str) else tuple(m.id)): (
                m.string if isinstance(m.string, str) else m.string[0]
            )
            for m in read_po(handle)
            if m.id
        }


def served_text(msgid):
    # A plural message as its singular, read from the catalogs directly:
    # flask_babel's ngettext would fill in placeholders it is not given.
    if isinstance(msgid, str):
        return gettext(msgid)
    return get_translations().ngettext(msgid[0], msgid[1], 1)


def translations(app, locale, msgids):
    with app.test_request_context("/"):
        session["locale"] = locale
        return {msgid: served_text(msgid) for msgid in msgids}


def test_product_catalog_wins_over_the_features(app):
    """Registered last on purpose: a msgid a feature also translates must
    still read as the product chose."""
    for locale in ("en", "es"):
        catalog = product_catalog(locale)
        served = translations(app, locale, catalog)
        assert {k: v for k, v in served.items() if v != catalog[k]} == {}, locale


def test_english_template_texts_are_spanish_on_the_spanish_site(app):
    english = template_msgids() - set(product_catalog("en")) - SAME_IN_BOTH
    served = translations(app, "es", english)
    untranslated = {msgid for msgid, text in served.items() if text == msgid}
    assert untranslated - KNOWN_UNTRANSLATED_ES == set(), "new untranslated texts"
    assert KNOWN_UNTRANSLATED_ES - untranslated == set(), (
        "translated now: remove from KNOWN_UNTRANSLATED_ES"
    )


def test_bundled_translations_match_the_seeded_content(app):
    """A key in content_translations/*.json that matches nothing is skipped
    without a word; seeding the demo data and loading the bundle shows it.

    Per-edition roles (organizacion-xi...) only exist in the production
    data, so for roles the check is the other way round: every seeded role
    has its translation."""
    with app.app_context():
        for name in (
            "AboutSeeder",
            "EditionsSeeder",
            "TeamSeeder",
            "SettingsSeeder",
            "SurveySeeder",
        ):
            getattr(seeders, name)().run()
        report = import_bundled()
        roles = Role.query.count()
    for locale, entities in report.items():
        for entity, (loaded, in_file) in entities.items():
            if entity == "role":
                assert loaded == roles, (locale, entity)
            else:
                assert loaded == in_file, (locale, entity)
