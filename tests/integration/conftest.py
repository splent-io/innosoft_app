"""Integration tests: the real app, its features and the test database.

They need the SPLENT environment (framework, features, MariaDB), so they run
with `splent product:test` or in the CI. Without it the
whole directory is skipped.

The framework's fixtures drop and recreate every table of the TEST database
(MARIADB_TEST_DATABASE) before each test. Never point them at a real one.
"""

import pytest

pytest.importorskip("splent_framework")

from splent_framework.db import db  # noqa: E402
from splent_framework.fixtures.fixtures import test_app, test_client  # noqa: E402,F401


@pytest.fixture
def app(test_client, test_app):  # noqa: F811
    """The app, with a clean database (test_client resets it)."""
    return test_app


@pytest.fixture
def client(test_client):  # noqa: F811
    return test_client


def add(app, *items):
    """Store ``items`` and return their ids, outside any request."""
    with app.app_context():
        db.session.add_all(items)
        db.session.commit()
        return [item.id for item in items]


def speak(client, locale):
    """Make the client's next requests read the site in ``locale``."""
    with client.session_transaction() as session:
        session["locale"] = locale


def page(client, path, locale="es"):
    speak(client, locale)
    response = client.get(path)
    return response, response.get_data(as_text=True)
