"""The homepage's thank-you once the current edition's last event is over.

The homepage hero (templates/editions/hooks/home_hero.html) goes through
three stages: the countdown, InnoNews while the event runs (innonews.js), and
from the end of the last event a thank-you from the team with a carousel of
the edition's photos, and "See the photos" in place of "See the programme".
It stays until another edition is flagged as current. The photos are the ones
attached to the edition: without any, neither the carousel nor the button.

The end is the latest end time among the edition's published events, or
the start time of one with no end. Times are local, naive, as the events
feature stores them, so "now" is taken in Madrid's time. The browser
repeats the comparison (innonews.js) to switch a page left open as the
ceremony ends.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

ZONE = "Europe/Madrid"
PHOTO_LIMIT = 45


def closing_time(events):
    """When the last of ``events`` ends, or None if none has a time."""
    times = [e.ends_at or e.starts_at for e in events]
    times = [t for t in times if t is not None]
    return max(times) if times else None


def local_now() -> datetime:
    """Now in Madrid, naive, comparable with the events' times."""
    return datetime.now(ZoneInfo(ZONE)).replace(tzinfo=None)


def thanks_time(editions, edition):
    """The end of ``edition``'s last event, through the editions context
    (``editions.programme``), or None."""
    return closing_time(
        [e for day in editions.programme(edition) for e in day["events"]]
    )


def thanks_gallery(editions, edition):
    """The carousel's photos and the link to browse them all."""
    from flask import url_for

    return editions.photos(edition)[:PHOTO_LIMIT], url_for(
        "editions.detail", slug=edition.slug, _anchor="fotos"
    )


def template_globals() -> dict:
    return {
        "innosoft_thanks_time": thanks_time,
        "innosoft_local_now": local_now,
        "innosoft_thanks_gallery": thanks_gallery,
    }
