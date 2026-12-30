"""farewell.py: when the homepage switches to the thank-you.
Run: python3 -m unittest discover -s tests."""

import unittest
from datetime import datetime
from types import SimpleNamespace

from _support import load

farewell = load("farewell")


def event(starts=None, ends=None):
    return SimpleNamespace(starts_at=starts, ends_at=ends)


class ClosingTimeTests(unittest.TestCase):
    def test_the_latest_end_wins(self):
        closing = farewell.closing_time(
            [
                event(datetime(2026, 11, 19, 9, 30), datetime(2026, 11, 19, 12, 30)),
                event(datetime(2026, 11, 19, 12, 45), datetime(2026, 11, 19, 13, 45)),
                event(datetime(2026, 11, 16, 10, 0), datetime(2026, 11, 16, 11, 0)),
            ]
        )
        self.assertEqual(closing, datetime(2026, 11, 19, 13, 45))

    def test_an_event_with_no_end_counts_by_its_start(self):
        closing = farewell.closing_time(
            [
                event(datetime(2026, 11, 19, 9, 30), datetime(2026, 11, 19, 12, 30)),
                event(datetime(2026, 11, 19, 14, 0)),
            ]
        )
        self.assertEqual(closing, datetime(2026, 11, 19, 14, 0))

    def test_no_times_no_closing(self):
        self.assertIsNone(farewell.closing_time([]))
        self.assertIsNone(farewell.closing_time([event()]))

    def test_the_thanks_read_every_day_of_the_programme(self):
        editions = SimpleNamespace(
            programme=lambda edition: [
                {"date": None, "events": [event()]},
                {"date": "16", "events": [event(datetime(2026, 11, 16, 10, 0))]},
                {
                    "date": "19",
                    "events": [
                        event(
                            datetime(2026, 11, 19, 12, 45),
                            datetime(2026, 11, 19, 13, 45),
                        )
                    ],
                },
            ]
        )
        self.assertEqual(
            farewell.thanks_time(editions, None), datetime(2026, 11, 19, 13, 45)
        )

    def test_now_is_naive_like_the_events(self):
        self.assertIsNone(farewell.local_now().tzinfo)


if __name__ == "__main__":
    unittest.main()
