"""display.py's screen-sized copies of the photos for the viewer.
Run: python3 -m unittest discover -s tests."""

import os
import tempfile
import unittest

from _support import Stub, load

display = load(
    "display",
    {
        "flask": {"abort": Stub(), "send_file": Stub()},
        "splent_framework.storage": {"feature_storage": Stub()},
    },
)

try:
    from PIL import Image
except ImportError:  # Pillow is a dependency of the app, not of the tests.
    Image = None


class DisplayNameTests(unittest.TestCase):
    def test_photos_get_a_webp_copy_named_after_the_whole_file(self):
        self.assertEqual(display.display_name("DSC04236.JPG"), "DSC04236.JPG.webp")
        self.assertEqual(display.display_name("logo.png"), "logo.png.webp")
        self.assertEqual(display.display_name("a.webp"), "a.webp.webp")

    def test_other_files_and_paths_get_none(self):
        for name in (
            "",
            "anim.gif",
            "doc.pdf",
            "../etc/passwd.jpg",
            "thumbs/a.jpg",
            "a\\b.jpg",
            ".hidden.jpg",
            "noextension",
        ):
            self.assertIsNone(display.display_name(name), name)


class StaleTests(unittest.TestCase):
    def test_missing_or_older_copy_is_stale(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "a.jpg")
            copy = os.path.join(folder, "a.jpg.webp")
            open(source, "w").close()
            self.assertTrue(display.is_stale(source, copy))
            open(copy, "w").close()
            os.utime(source, (2000, 2000))
            os.utime(copy, (1000, 1000))
            self.assertTrue(display.is_stale(source, copy))
            os.utime(copy, (3000, 3000))
            self.assertFalse(display.is_stale(source, copy))


@unittest.skipIf(Image is None, "Pillow not installed")
class MakeCopyTests(unittest.TestCase):
    def test_copy_is_a_webp_no_larger_than_max_side_and_upright(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "a.jpg")
            copy = os.path.join(folder, "a.jpg.webp")
            image = Image.new("RGB", (3000, 2000), "red")
            exif = image.getexif()
            exif[0x0112] = 6  # Orientation: rotate 90° to show upright.
            image.save(source, "JPEG", exif=exif)
            display.make_copy(source, copy, max_side=1600)
            with Image.open(copy) as result:
                self.assertEqual(result.format, "WEBP")
                self.assertEqual(result.size, (1067, 1600))
            self.assertEqual(sorted(os.listdir(folder)), ["a.jpg", "a.jpg.webp"])
            self.assertEqual(os.stat(copy).st_mode & 0o777, 0o644)

    def test_transparency_is_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "logo.png")
            copy = os.path.join(folder, "logo.png.webp")
            Image.new("RGBA", (100, 100), (0, 0, 0, 0)).save(source)
            display.make_copy(source, copy)
            with Image.open(copy) as result:
                self.assertEqual(result.mode, "RGBA")
                self.assertEqual(result.size, (100, 100))

    def test_unreadable_file_raises_and_leaves_no_temporary(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "broken.jpg")
            with open(source, "w") as handle:
                handle.write("not an image")
            with self.assertRaises(Exception):
                display.make_copy(source, os.path.join(folder, "broken.jpg.webp"))
            self.assertEqual(os.listdir(folder), ["broken.jpg"])


if __name__ == "__main__":
    unittest.main()
