"""Run without SPLENT dependencies: python3 -m unittest discover -s tests."""

import importlib.util
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
import unittest


spec = importlib.util.spec_from_file_location(
    "programme", Path(__file__).parents[1] / "src/innosoft_app/programme.py"
)
programme = importlib.util.module_from_spec(spec)
spec.loader.exec_module(programme)


def event(hour=None, minute=0, duration=None, room="A0.11"):
    start = datetime(2026, 11, 16, hour, minute) if hour is not None else None
    return SimpleNamespace(
        starts_at=start,
        ends_at=start + timedelta(minutes=duration) if start and duration else None,
        room=room,
    )


def layout(*events):
    return programme.calendar_days(
        [{"date": date(2026, 11, 16), "events": list(events)}]
    )[0]


class ProgrammeTests(unittest.TestCase):
    def test_overlapping_events_in_same_room_have_separate_lanes(self):
        day = layout(event(9, 30, 120), event(9, 30, 180), event(11, 30, 60))
        first, second, third = day["events"]
        self.assertNotEqual(first["column"], second["column"])
        self.assertEqual(first["column"], third["column"])
        self.assertEqual(first["stop"], third["row"])
        self.assertEqual(day["rooms"][0]["span"], 2)

    def test_exact_non_half_hour_boundaries_are_preserved(self):
        day = layout(event(10, 40, 110), event(12, 45, 60, room="B1.33"))
        self.assertEqual(
            [row["label"] for row in day["times"]], ["10:40", "12:30", "12:45"]
        )
        self.assertEqual(day["events"][0]["stop"], 3)

    def test_missing_times_stay_visible_without_fabricated_end(self):
        undated, all_day, unknown_end = event(), event(0), event(17, 30)
        day = layout(undated, all_day, event(9, duration=60), unknown_end)
        self.assertEqual(day["untimed"], [undated, all_day])
        self.assertIsNone(day["events"][-1]["end"])
        self.assertGreater(day["events"][-1]["stop"], day["events"][-1]["row"])

    def test_overnight_event_is_clipped_at_day_boundary(self):
        day = layout(event(23, 30, 120))
        self.assertEqual(day["events"][0]["end"], 1440)

    def test_missing_room_and_date_and_empty_programme(self):
        self.assertEqual(programme.calendar_days([]), [])
        day = programme.calendar_days([{"date": None, "events": [event()]}])[0]
        self.assertEqual(len(day["untimed"]), 1)
        self.assertEqual(day["columns"], 0)
        self.assertEqual(
            layout(event(9, duration=60, room=None))["rooms"][0]["name"], ""
        )

    def test_edition_stands_leave_the_days_once_each(self):
        def item(title, kind):
            return SimpleNamespace(title=title, kind=kind)

        arus, stand, innosoft, talk = (
            item("Stand de ARUS", "stand"),
            item("Stand Empresa", "stand"),
            item("Stands Innosoft", "stand"),
            item("Charla", "talk"),
        )
        days, stands = programme.split_stands(
            [
                {"date": date(2026, 11, 16), "events": [stand, innosoft, talk]},
                {
                    "date": date(2026, 11, 17),
                    "events": [item("Stand Empresa", "stand"), arus],
                },
                {
                    "date": date(2026, 11, 18),
                    "events": [item("stand empresa", "stand")],
                },
            ]
        )
        self.assertEqual(stands, [stand])
        self.assertEqual([d["events"] for d in days], [[innosoft, talk], [arus]])

    def test_rooms_ordered_by_first_activity_then_name(self):
        day = layout(event(11, room="b2"), event(9, room="C1"), event(11, room="A3"))
        self.assertEqual([room["name"] for room in day["rooms"]], ["C1", "A3", "b2"])

    def test_midnight_start_with_an_end_is_timed(self):
        day = layout(event(0, duration=60))
        self.assertEqual(day["untimed"], [])
        self.assertEqual((day["events"][0]["start"], day["events"][0]["end"]), (0, 60))

    def test_end_not_after_start_is_treated_as_unknown(self):
        broken = event(10)
        broken.ends_at = broken.starts_at - timedelta(minutes=30)
        self.assertIsNone(layout(broken)["events"][0]["end"])

    def test_time_labels_omit_the_closing_boundary(self):
        day = layout(event(9, duration=90))
        self.assertEqual([row["label"] for row in day["times"]], ["09:00"])
        self.assertEqual(day["events"][0]["stop"], 3)


def item(title, kind="stand"):
    return SimpleNamespace(title=title, kind=kind)


class EditionStandTests(unittest.TestCase):
    def test_kind_is_compared_loosely(self):
        self.assertTrue(programme.is_edition_stand(item("Empresa", " Stand ")))
        self.assertFalse(programme.is_edition_stand(item("Empresa", "talk")))
        self.assertFalse(programme.is_edition_stand(item("Empresa", None)))

    def test_day_bound_stands_stay_in_their_day(self):
        for title in (
            "Stands Innosoft",
            "stands innosoft 2026",
            "Stand de ARUS",
            "arus",
        ):
            with self.subTest(title=title):
                self.assertFalse(programme.is_edition_stand(item(title)))

    def test_similar_names_are_not_day_bound(self):
        for title in ("Stand Arusa", "Stand Innosoft", "Mis stands innosoft", None):
            with self.subTest(title=title):
                self.assertTrue(programme.is_edition_stand(item(title)))

    def test_stands_deduplicated_loosely_and_sorted(self):
        zeta, alpha = item("Zeta"), item("alpha")
        days, stands = programme.split_stands(
            [
                {"date": date(2026, 11, 16), "events": [zeta, alpha]},
                {
                    "date": date(2026, 11, 18),
                    "events": [item("  ZETA "), item("Alpha")],
                },
            ]
        )
        self.assertEqual(stands, [alpha, zeta])
        self.assertEqual(days, [])

    def test_days_keep_their_other_keys(self):
        talk = item("Charla", "talk")
        days, _ = programme.split_stands(
            [{"date": date(2026, 11, 16), "label": "Lunes", "events": [talk]}]
        )
        self.assertEqual(
            days, [{"date": date(2026, 11, 16), "label": "Lunes", "events": [talk]}]
        )


if __name__ == "__main__":
    unittest.main()
