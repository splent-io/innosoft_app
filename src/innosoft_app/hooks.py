from flask import render_template, request, url_for
from markupsafe import Markup

from splent_io.splent_feature_editions.context import current_context


def events_list_content():
    """Same as splent_feature_editions' events.list.content hook, minus the
    edition switcher. Wired in via replace_template_hook in __init__.py."""
    current = current_context().current
    if not current:
        return ""
    return Markup(
        render_template(
            "overrides/events_list_content.html",
            editions=current_context(),
            current=current,
        )
    )


def confetti_script():
    """Confetti on a page whose countdown has reached zero (the event has
    started). static/js/confetti.js decides in the browser; registered on
    layout.scripts in __init__.py."""
    src = url_for("static", filename="js/confetti.js")
    return Markup(f'<script src="{src}" defer></script>')


def innonews_stylesheet():
    """InnoNews on the homepage. When the countdown reaches zero it gives way
    to the next events (templates/editions/hooks/home_hero.html). Registered
    on layout.head and layout.scripts in __init__.py; homepage only."""
    if request.endpoint != "public.index":
        return ""
    href = url_for("static", filename="css/innonews.css")
    return Markup(f'<link rel="stylesheet" href="{href}">')


def innonews_script():
    if request.endpoint != "public.index":
        return ""
    src = url_for("static", filename="js/innonews.js")
    return Markup(f'<script src="{src}" defer></script>')


def eventbrite_stylesheet():
    if request.endpoint != "events.detail":
        return ""
    href = url_for("static", filename="css/eventbrite.css")
    return Markup(f'<link rel="stylesheet" href="{href}">')


def eventbrite_script():
    if request.endpoint != "events.detail":
        return ""
    return Markup(render_template("eventbrite/enhancement.html"))
