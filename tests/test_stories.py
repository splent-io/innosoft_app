"""stories.py's grouping of the gallery for the viewer's stories mode.
Run: python3 -m unittest discover -s tests."""

import unittest

from _support import load

stories = load("stories")


def photo(src, caption="", edition="", number=None):
    return {
        "src": src,
        "thumb": f"t/{src}",
        "caption": caption,
        "edition": edition,
        "number": number,
    }


def summary(groups):
    return [
        (g["edition"], g["activity"], [p["src"] for p in g["items"]]) for g in groups
    ]


class GroupStoriesTests(unittest.TestCase):
    def test_editions_newest_first_and_photos_in_upload_order(self):
        # Gallery order: newest upload first.
        groups = stories.group_stories(
            [
                photo("b2", "Talk", "XIII", 13),
                photo("old", "Jam", "XI", 11),
                photo("old2", "Jam", "XI", 11),
                photo("b1", "Talk", "XIII", 13),
                photo("a2", "Opening", "XIII", 13),
                photo("a1", "Opening", "XIII", 13),
            ]
        )
        self.assertEqual(
            summary(groups),
            [
                ("XIII", "Opening", ["a1", "a2"]),
                ("XIII", "Talk", ["b1", "b2"]),
                ("XI", "Jam", ["old2", "old"]),
            ],
        )

    def test_titles_no_other_photo_shares_go_together_under_the_edition(self):
        groups = stories.group_stories(
            [
                photo("x", "Portrait", "XI", 11),
                photo("y", "Logo", "XI", 11),
                photo("z", "", "XI", 11),
            ]
        )
        self.assertEqual(summary(groups), [("XI", "", ["z", "y", "x"])])

    def test_photos_in_no_edition_play_last(self):
        groups = stories.group_stories(
            [
                photo("loose", "Misc"),
                photo("p", "Talk", "XIII", 13),
                photo("q", "Talk", "XIII", 13),
            ]
        )
        self.assertEqual([g["edition"] for g in groups], ["XIII", ""])

    def test_activity_is_the_title_not_each_photos_alt_text(self):
        groups = stories.group_stories(
            [
                dict(
                    photo("a", "Two people shaking hands", "XIII", 13),
                    activity="Closing",
                ),
                dict(photo("b", "A diploma", "XIII", 13), activity="Closing"),
            ]
        )
        self.assertEqual(summary(groups), [("XIII", "Closing", ["b", "a"])])
        self.assertEqual(groups[0]["items"][0]["caption"], "A diploma")

    def test_item_keeps_only_what_the_viewer_needs(self):
        item = stories.group_stories([photo("a", "T", "X", 10)])[0]["items"][0]
        self.assertEqual(item, {"src": "a", "thumb": "t/a", "caption": "T"})


if __name__ == "__main__":
    unittest.main()
