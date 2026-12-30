"""media_folders.py's helpers for the admin's upload-to-a-folder form.
Run: python3 -m unittest discover -s tests."""

import unittest

from _support import load

media_folders = load("media_folders")


class FolderTests(unittest.TestCase):
    def test_folder_label_joins_what_there_is(self):
        self.assertEqual(
            media_folders.folder_label("InnoSoft Days XIV", "Opening"),
            "InnoSoft Days XIV · Opening",
        )
        self.assertEqual(
            media_folders.folder_label("InnoSoft Days XIV", ""), "InnoSoft Days XIV"
        )
        self.assertEqual(media_folders.folder_label("", "Opening"), "Opening")
        self.assertEqual(media_folders.folder_label("", ""), "")

    def test_activities_once_per_edition_sorted_and_without_blanks(self):
        rows = [
            (2, "Opening"),
            (2, "innosoft stand"),
            (2, "Opening"),
            (2, ""),
            (2, None),
            (1, "Closing"),
            (1, "  Closing  "),
        ]
        self.assertEqual(
            media_folders.activities_by_edition(rows),
            {
                2: ["innosoft stand", "Opening"],
                1: ["Closing"],
            },
        )


if __name__ == "__main__":
    unittest.main()
