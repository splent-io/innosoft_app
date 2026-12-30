"""Content translations: overlay rules and the bundled JSON files.

Run: python3 -m unittest discover -s tests. Reading and writing the
translation table needs a database and is left to the integration tests.
"""

import json
from types import SimpleNamespace
import re
import unittest
from unittest import mock

from _support import SRC, Stub, load


content_i18n = load(
    "content_i18n",
    {
        "flask": {
            "current_app": Stub(),
            "g": Stub(),
            "has_request_context": Stub(),
            "request": Stub(),
        },
        "flask_babel": {"get_locale": Stub()},
        "splent_framework.db": {
            "db": SimpleNamespace(
                Model=object,
                Column=Stub(),
                Integer=Stub(),
                String=Stub(),
                Text=Stub(),
                DateTime=Stub(),
                UniqueConstraint=Stub(),
                Index=Stub(),
            )
        },
        "sqlalchemy": {"delete": Stub(), "event": Stub(), "select": Stub()},
        "sqlalchemy.dialects.mysql": {"LONGTEXT": Stub()},
        "sqlalchemy.exc": {
            "SQLAlchemyError": type("SQLAlchemyError", (Exception,), {})
        },
        "sqlalchemy.orm.attributes": {"set_committed_value": Stub()},
    },
)
ENTITIES = content_i18n.ENTITIES
BUNDLED = sorted((SRC / "content_translations").glob("*.json"))


def in_request(path="/", locale="en", default="es", config=True):
    """Patch the request globals ``reading_locale`` looks at."""
    app_config = {"BABEL_DEFAULT_LOCALE": default} if config else {}
    return mock.patch.multiple(
        content_i18n,
        has_request_context=lambda: True,
        request=SimpleNamespace(path=path),
        get_locale=lambda: locale,
        current_app=SimpleNamespace(config=app_config),
    )


class ReadingLocaleTests(unittest.TestCase):
    def test_outside_a_request_shows_the_original(self):
        with mock.patch.object(content_i18n, "has_request_context", lambda: False):
            self.assertIsNone(content_i18n.reading_locale())

    def test_public_page_in_another_language_is_translated(self):
        with in_request("/editions/innosoft-days-xiv"):
            self.assertEqual(content_i18n.reading_locale(), "en")

    def test_admin_always_shows_the_original(self):
        for path in ("/admin", "/admin/", "/admin/editions/1/edit"):
            with self.subTest(path=path), in_request(path):
                self.assertIsNone(content_i18n.reading_locale())

    def test_only_the_admin_prefix_itself_is_excluded(self):
        with in_request("/administracion"):
            self.assertEqual(content_i18n.reading_locale(), "en")

    def test_default_or_unknown_language_shows_the_original(self):
        for patch in (
            in_request(locale="es"),
            in_request(locale=None),
            in_request(locale=""),
        ):
            with patch:
                self.assertIsNone(content_i18n.reading_locale())

    def test_default_language_falls_back_to_spanish(self):
        with in_request(locale="es", config=False):
            self.assertIsNone(content_i18n.reading_locale())
        with in_request(locale="en", config=False):
            self.assertEqual(content_i18n.reading_locale(), "en")


class ApplyTests(unittest.TestCase):
    """_apply swaps translated fields in, with the table read stubbed."""

    entity = content_i18n.Entity(
        "question",
        "unused:Question",
        ("prompt", "help", "options"),
        json_fields=("options",),
    )

    def apply(self, values, locale="en", attrs=None):
        item = SimpleNamespace(
            id=7, prompt="¿Qué tal?", help="Ayuda", options={"a": "Sí"}
        )
        written = {}
        with mock.patch.multiple(
            content_i18n,
            reading_locale=lambda: locale,
            _table=lambda _entity, _locale: {7: values},
            set_committed_value=lambda target, name, value: written.__setitem__(
                name, value
            ),
        ):
            content_i18n._apply(self.entity, item, attrs)
        return written

    def test_translated_fields_are_written(self):
        self.assertEqual(
            self.apply({"prompt": "How was it?"}), {"prompt": "How was it?"}
        )

    def test_original_language_changes_nothing(self):
        self.assertEqual(self.apply({"prompt": "How was it?"}, locale=None), {})

    def test_item_without_translations_changes_nothing(self):
        self.assertEqual(self.apply({}), {})

    def test_unknown_or_empty_fields_are_ignored(self):
        self.assertEqual(self.apply({"title": "X", "help": ""}), {})

    def test_refresh_only_touches_the_refreshed_attributes(self):
        values = {"prompt": "How was it?", "help": "Help"}
        self.assertEqual(self.apply(values, attrs={"help"}), {"help": "Help"})

    def test_json_fields_are_decoded_and_bad_json_skipped(self):
        self.assertEqual(
            self.apply({"options": '{"a": "Yes"}'}), {"options": {"a": "Yes"}}
        )
        self.assertEqual(self.apply({"options": "{not json"}), {})


class EntityKeyTests(unittest.TestCase):
    def test_key_by_column(self):
        self.assertEqual(ENTITIES["edition"].key_of(SimpleNamespace(slug="xiv")), "xiv")
        self.assertEqual(
            ENTITIES["setting"].key_of(SimpleNamespace(key="partners_title")),
            "partners_title",
        )

    def test_question_key_is_survey_slug_and_order(self):
        question = SimpleNamespace(survey=SimpleNamespace(slug="calidad"), order=3)
        self.assertEqual(ENTITIES["question"].key_of(question), "calidad:3")

    def test_missing_feature_is_not_an_error(self):
        entity = content_i18n.Entity("x", "no_such_package.models:Thing", ("name",))
        self.assertIsNone(entity.load())


class BundledTranslationsTests(unittest.TestCase):
    """import_data skips what it does not know without a word, so a typo in
    the JSON files would silently leave a text untranslated."""

    def test_there_is_at_least_one_bundle(self):
        self.assertTrue(BUNDLED)

    def test_bundles_only_name_known_entities_and_fields(self):
        for path in BUNDLED:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertIsInstance(data, dict)
            for name, entries in data.items():
                with self.subTest(file=path.name, entity=name):
                    self.assertIn(name, ENTITIES)
                    self.assertIsInstance(entries, dict)
                    fields = set(ENTITIES[name].fields)
                    for key, values in entries.items():
                        self.assertIsInstance(values, dict, key)
                        self.assertLessEqual(set(values), fields, key)

    def test_texts_are_non_empty_and_json_fields_structured(self):
        for path in BUNDLED:
            data = json.loads(path.read_text(encoding="utf-8"))
            for name, entries in data.items():
                json_fields = ENTITIES[name].json_fields
                for key, values in entries.items():
                    for field, text in values.items():
                        with self.subTest(file=path.name, item=f"{name}:{key}.{field}"):
                            if field in json_fields:
                                self.assertIsInstance(text, (dict, list))
                                self.assertTrue(text)
                            else:
                                self.assertIsInstance(text, str)
                                self.assertTrue(text.strip())

    def test_question_keys_are_survey_slug_and_order(self):
        for path in BUNDLED:
            data = json.loads(path.read_text(encoding="utf-8"))
            surveys = set(data.get("survey", {}))
            for key in data.get("question", {}):
                with self.subTest(file=path.name, key=key):
                    match = re.fullmatch(r"(.+):(\d+)", key)
                    self.assertIsNotNone(match)
                    if surveys:
                        self.assertIn(match.group(1), surveys)


if __name__ == "__main__":
    unittest.main()
