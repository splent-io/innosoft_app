import os

from flask_babel import gettext as _
from splent_framework.app_factory import create_splent_app
from splent_framework.hooks.template_hooks import (
    register_template_hook,
    replace_template_hook,
)
from splent_framework.managers.locale_manager import LocaleManager

from innosoft_app import display, farewell, hooks, media_folders, stories, viewer
from innosoft_app.content_i18n import install_overlay
from innosoft_app.programme import calendar_days, split_stands


def create_app(config_name=None):
    # No profile named: the framework follows SPLENT_ENV (dev, prod, test).
    app = create_splent_app(__name__, config_name)

    # The programme as a calendar. See programme.py.
    app.jinja_env.globals["innosoft_calendar_days"] = calendar_days
    app.jinja_env.globals["innosoft_split_stands"] = split_stands
    replace_template_hook("events.list.content", hooks.events_list_content)

    # The homepage while the event runs and once it is over: the next events,
    # confetti and the thank-you. See hooks.py and farewell.py.
    app.jinja_env.globals.update(farewell.template_globals())
    register_template_hook("layout.head", hooks.innonews_stylesheet, order=1100)
    register_template_hook("layout.scripts", hooks.confetti_script, order=1100)
    register_template_hook("layout.scripts", hooks.innonews_script, order=1200)

    # Eventbrite links as buttons. See hooks.py.
    register_template_hook("layout.head", hooks.eventbrite_stylesheet, order=1101)
    register_template_hook("layout.scripts", hooks.eventbrite_script, order=1201)

    # The photos: the viewer, the gallery by edition and activity, copies the
    # size of a screen, and the upload into an edition.
    viewer.register()
    stories.register(app)
    display.register(app)
    media_folders.register(app)

    # The product's own catalog. Its msgids are the Spanish texts the product
    # chooses (site copy, the *_NAV_LABEL of pyproject.toml), which no feature
    # catalog can hold. Registered last, so it wins a shared message.
    LocaleManager.register_translation_dir(
        app, os.path.join(os.path.dirname(__file__), "translations")
    )

    # Content from the database in the reader's language. See content_i18n.py.
    install_overlay()

    @app.context_processor
    def translated_labels():
        # The post feature hands its label to templates as the raw setting.
        # A context processor registered later wins the name.
        label = app.config.get("POST_NAV_LABEL")
        return {"post_section_label": _(label)} if label else {}

    return app
