"""English (and any other language) versions of the content kept in the database.

Interface strings go through gettext (see translations/). Content that
administrators edit lives in the database, one row per item and language
here, so it needs its own layer (legal documents have a text per language in
their feature already):

    * The item's own row stays the text in the default language.
    * While a request reads an item, its translated fields are swapped in on
      the instance. ``set_committed_value`` writes the attribute without
      marking it dirty, so a flush never stores a translation over the
      original.
    * /admin and anything outside a request (seeders, commands) always see
      the original, because that is what the admin forms edit.
    * A field with no translation keeps the original. A failure here costs
      the translation, never the page.

``content_translations/<locale>.json`` holds the bundled translations and
TranslationsSeeder loads them. The table belongs to the product, not to a
feature, so ``splent db:upgrade`` does not know it: ``ensure_table`` creates it
the first time a request needs it.
"""

import importlib
import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime, UTC
from collections.abc import Callable

from flask import current_app, g, has_request_context, request
from flask_babel import get_locale
from splent_framework.db import db
from sqlalchemy import delete, event, select
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm.attributes import set_committed_value

logger = logging.getLogger(__name__)

ADMIN_PREFIX = "/admin"


class ContentTranslation(db.Model):
    __tablename__ = "content_translation"
    __table_args__ = (
        db.UniqueConstraint(
            "entity", "entity_id", "field", "locale", name="uq_content_translation"
        ),
        db.Index("ix_content_translation_lookup", "entity", "locale"),
    )

    id = db.Column(db.Integer, primary_key=True)
    entity = db.Column(db.String(64), nullable=False)
    entity_id = db.Column(db.Integer, nullable=False)
    field = db.Column(db.String(64), nullable=False)
    locale = db.Column(db.String(16), nullable=False)
    value = db.Column(db.Text().with_variant(LONGTEXT, "mysql"), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


@dataclass
class Entity:
    """A model of a feature whose fields can be translated.

    ``key`` identifies an item across databases (a column name, or a callable
    for a model without one); the JSON files are keyed by it.
    """

    name: str
    path: str  # "package.module:Class"
    fields: tuple
    key: str | Callable = "slug"
    json_fields: tuple = ()
    model: type | None = None

    def load(self):
        """The model class, or None when its feature is not installed."""
        if self.model is None:
            module, _, cls = self.path.partition(":")
            try:
                self.model = getattr(importlib.import_module(module), cls)
            except ImportError:
                return None
        return self.model

    def key_of(self, item) -> str:
        return self.key(item) if callable(self.key) else str(getattr(item, self.key))


_P = "splent_io.splent_feature_"
ENTITIES = {
    e.name: e
    for e in (
        Entity(
            "edition",
            f"{_P}editions.models:Edition",
            ("venue", "summary", "description"),
        ),
        Entity("about", f"{_P}about.models:AboutSection", ("title", "content")),
        Entity("role", f"{_P}team.models:Role", ("name",)),
        Entity(
            "survey",
            f"{_P}survey.models:Survey",
            ("title", "intro", "thank_you"),
        ),
        Entity(
            "question",
            f"{_P}survey.models:SurveyQuestion",
            ("section", "prompt", "help", "options"),
            key=lambda question: f"{question.survey.slug}:{question.order}",
            json_fields=("options",),
        ),
        Entity("setting", f"{_P}settings.models:Setting", ("value",), key="key"),
    )
}

_installed: set[str] = set()
_table_ready = False


def ensure_table() -> None:
    """Create content_translation if the database does not have it.

    Once per process, on a connection of its own. Not when the app starts: a
    table made then would keep ``splent db:upgrade`` from seeing that the
    database is new, and it would not be seeded.
    """
    global _table_ready
    if not _table_ready:
        ContentTranslation.__table__.create(db.engine, checkfirst=True)
        _table_ready = True


def reading_locale() -> str | None:
    """The language to overlay in this request, or None for the original."""
    if not has_request_context():
        return None
    path = request.path
    if path == ADMIN_PREFIX or path.startswith(ADMIN_PREFIX + "/"):
        return None
    locale = str(get_locale() or "")
    default = current_app.config.get("BABEL_DEFAULT_LOCALE", "es")
    return locale if locale and locale != default else None


def _table(entity: Entity, locale: str) -> dict:
    """``{entity_id: {field: value}}``, read once per request and entity.

    On its own connection: the session must not run SQL while it is in the
    middle of loading the row that got us here.
    """
    cache = g.setdefault("_content_translations", {})
    if (entity.name, locale) not in cache:
        table: dict = {}
        columns = ContentTranslation.__table__.c
        query = select(columns.entity_id, columns.field, columns.value).where(
            columns.entity == entity.name, columns.locale == locale
        )
        try:
            ensure_table()
            with db.engine.connect() as connection:
                for entity_id, name, value in connection.execute(query):
                    table.setdefault(entity_id, {})[name] = value
        except SQLAlchemyError:
            logger.warning("Translations of %s unreadable", entity.name, exc_info=True)
        cache[(entity.name, locale)] = table
    return cache[(entity.name, locale)]


def _apply(entity: Entity, item, attrs=None) -> None:
    locale = reading_locale()
    if locale is None:
        return
    values = _table(entity, locale).get(item.id)
    if not values:
        return
    for name in entity.fields:
        if name not in values or (attrs is not None and name not in attrs):
            continue
        value = values[name]
        if name in entity.json_fields:
            try:
                value = json.loads(value)
            except ValueError:
                continue
        if value:
            set_committed_value(item, name, value)


def install_overlay() -> None:
    """Attach the listeners, once per model however many apps are created."""
    for entity in ENTITIES.values():
        if entity.name in _installed or entity.load() is None:
            continue
        _installed.add(entity.name)
        _listen(entity)


def _listen(entity: Entity) -> None:
    def on_load(target, _context):
        _apply(entity, target)

    def on_refresh(target, _context, attrs):
        _apply(entity, target, attrs)

    def on_delete(_mapper, connection, target):
        ensure_table()
        # An item's translations go with it, so a reused id starts clean.
        columns = ContentTranslation.__table__.c
        connection.execute(
            delete(ContentTranslation.__table__).where(
                columns.entity == entity.name, columns.entity_id == target.id
            )
        )

    event.listen(entity.model, "load", on_load)
    event.listen(entity.model, "refresh", on_refresh)
    event.listen(entity.model, "after_delete", on_delete)


def import_data(locale: str, data: dict) -> dict:
    """Load ``{entity: {item key: {field: text}}}`` for one language.

    An item the database does not have is skipped rather than an error: the
    data is a file that outlives any one database. Answers
    ``{entity: (loaded, in file)}`` so a mismatch of keys shows.
    """
    ensure_table()
    report = {}
    for name, entries in data.items():
        entity = ENTITIES.get(name)
        if entity is None or entity.load() is None:
            continue
        by_key = {entity.key_of(item): item for item in entity.model.query.all()}
        existing = {
            (row.entity_id, row.field): row
            for row in ContentTranslation.query.filter_by(entity=name, locale=locale)
        }
        loaded = 0
        for key, fields in entries.items():
            item = by_key.get(key)
            if item is None:
                continue
            for field_name, text in fields.items():
                if field_name not in entity.fields:
                    continue
                if field_name in entity.json_fields:
                    text = json.dumps(text, ensure_ascii=False)
                row = existing.get((item.id, field_name))
                if row:
                    row.value = text
                else:
                    db.session.add(
                        ContentTranslation(
                            entity=name,
                            entity_id=item.id,
                            field=field_name,
                            locale=locale,
                            value=text,
                        )
                    )
            loaded += 1
        report[name] = (loaded, len(entries))
    db.session.commit()
    return report


BUNDLED = os.path.join(os.path.dirname(__file__), "content_translations")


def import_bundled() -> dict:
    """Load every ``content_translations/<locale>.json`` that ships with the product."""
    report = {}
    for name in sorted(os.listdir(BUNDLED)):
        locale, extension = os.path.splitext(name)
        if extension == ".json":
            with open(os.path.join(BUNDLED, name), encoding="utf-8") as handle:
                report[locale] = import_data(locale, json.load(handle))
    return report
