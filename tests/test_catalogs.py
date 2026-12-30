"""Interface translation catalogs (translations/<locale>/LC_MESSAGES).

The app reads the compiled .mo, people edit the .po: a .po changed without
recompiling ships untranslated. Needs Babel (Flask-Babel installs it).
Run: python3 -m unittest discover -s tests.
"""

import re
import unittest

from _support import SRC

try:
    from babel.messages.mofile import read_mo
    from babel.messages.pofile import read_po
except ImportError:  # pragma: no cover
    read_po = None

LOCALES = sorted(p.name for p in (SRC / "translations").iterdir() if p.is_dir())
PLACEHOLDER = re.compile(r"%\(\w+\)[sd]|\{\w*\}")


def catalog(locale, kind):
    path = SRC / "translations" / locale / "LC_MESSAGES" / f"messages.{kind}"
    with open(path, "rb") as handle:
        return (read_po if kind == "po" else read_mo)(handle)


def forms(text):
    """A message's text as a tuple of forms: one, or one per plural form."""
    return (text,) if isinstance(text, str) else tuple(text)


def messages(cat):
    """{msgid forms: msgstr forms}; a plural message has several of each."""
    return {forms(m.id): forms(m.string) for m in cat if m.id}


@unittest.skipIf(read_po is None, "Babel is not installed")
class CatalogTests(unittest.TestCase):
    def test_both_site_languages_have_a_catalog(self):
        self.assertEqual(LOCALES, ["en", "es"])

    def test_every_message_is_translated(self):
        for locale in LOCALES:
            for message in catalog(locale, "po"):
                if not message.id:
                    continue
                with self.subTest(locale=locale, msgid=message.id):
                    self.assertTrue(all(forms(message.string)), "empty msgstr")
                    self.assertNotIn("fuzzy", message.flags)

    def test_compiled_catalog_matches_its_source(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                self.assertEqual(
                    messages(catalog(locale, "mo")),
                    messages(catalog(locale, "po")),
                    f"recompile translations/{locale}/LC_MESSAGES/messages.mo",
                )

    def test_placeholders_survive_translation(self):
        for locale in LOCALES:
            for msgid, msgstr in messages(catalog(locale, "po")).items():
                # Every form of the translation keeps the singular's
                # placeholders.
                expected = sorted(PLACEHOLDER.findall(msgid[0]))
                for form in msgstr:
                    with self.subTest(locale=locale, msgid=msgid[0], form=form):
                        self.assertEqual(expected, sorted(PLACEHOLDER.findall(form)))


if __name__ == "__main__":
    unittest.main()
