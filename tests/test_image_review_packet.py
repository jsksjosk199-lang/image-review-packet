import base64
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from image_review_packet.sheet import collect, write_sheet

ROOT = Path(__file__).resolve().parents[1]
PIXEL = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")


class ContactTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.images = self.root / "images"
        self.images.mkdir()

    def test_recursive_case_insensitive_sorted_matching(self):
        (self.images / "z-last.gif").write_bytes(PIXEL)
        (self.images / "A-First.GIF").write_bytes(PIXEL)
        (self.images / "readme.txt").write_text("not included", encoding="utf-8")
        (self.images / "sub").mkdir()
        (self.images / "sub" / "piece.gif").write_bytes(PIXEL)
        flat = collect(self.images, False, "*.gif", 1024, 10)
        self.assertEqual([image.relative for image in flat], ["A-First.GIF", "z-last.gif"])
        nested = collect(self.images, True, "sub/*.GIF", 1024, 10)
        self.assertEqual([image.relative for image in nested], ["sub/piece.gif"])

    def test_rejects_over_budget_and_too_many_images(self):
        (self.images / "a.gif").write_bytes(PIXEL)
        (self.images / "b.gif").write_bytes(PIXEL)
        with self.assertRaisesRegex(ValueError, "--max-mib"):
            collect(self.images, False, "*", len(PIXEL), 2)
        with self.assertRaisesRegex(ValueError, "--max-images"):
            collect(self.images, False, "*", 1024, 1)

    def test_sheet_embeds_image_and_escapes_input(self):
        (self.images / "A & B.gif").write_bytes(PIXEL)
        source = collect(self.images, False, "*", 1024, 1)
        output = self.root / "sheet.html"
        size = write_sheet(output, "<img src=x> $sheet_id", source, 1024)
        sheet = output.read_text(encoding="utf-8")
        self.assertEqual(size, len(PIXEL))
        self.assertIn('&lt;img src=x&gt; $sheet_id', sheet)
        self.assertIn('data-path="A &amp; B.gif"', sheet)
        self.assertIn("data:image/gif;base64," + base64.b64encode(PIXEL).decode("ascii"), sheet)
        self.assertIn('default-src \'none\'', sheet)
        self.assertIsNotNone(re.search(r'const sheetId = "[a-f0-9]{64}"', sheet))
        write_sheet(output, "<img src=x> $sheet_id", source, 1024)
        self.assertEqual(sheet, output.read_text(encoding="utf-8"))

    def test_rejects_invalid_image_without_overwriting_output(self):
        (self.images / "fake.png").write_text("<svg>invalid</svg>", encoding="utf-8")
        source = collect(self.images, False, "*", 1024, 1)
        output = self.root / "sheet.html"
        output.write_text("previous review", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "image signature"):
            write_sheet(output, "Review", source, 1024)
        self.assertEqual(output.read_text(encoding="utf-8"), "previous review")

    def test_does_not_scan_links(self):
        external = self.root / "external"
        external.mkdir()
        (external / "private.gif").write_bytes(PIXEL)
        (self.images / "public.gif").write_bytes(PIXEL)
        linked = self.images / "linked"
        try:
            linked.symlink_to(external, target_is_directory=True)
        except OSError as error:
            if os.name != "nt" or not shutil.which("powershell.exe"):
                self.skipTest(f"Symbolic links unavailable: {error}")
            environment = dict(os.environ, CONTACT_PRESS_LINK=str(linked), CONTACT_PRESS_TARGET=str(external))
            junction = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                 "New-Item -ErrorAction Stop -ItemType Junction -Path $env:CONTACT_PRESS_LINK "
                 "-Target $env:CONTACT_PRESS_TARGET | Out-Null"],
                env=environment, capture_output=True, check=False,
            )
            if junction.returncode:
                self.skipTest("This volume does not allow creating a directory junction.")
        paths = collect(self.images, True, "*", 1024, 4)
        self.assertEqual([image.relative for image in paths], ["public.gif"])

    def test_command_produces_openable_html_and_rejects_wrong_extension(self):
        (self.images / "a.gif").write_bytes(PIXEL)
        output = self.root / "out.html"
        command = [sys.executable, "-m", "image_review_packet", str(self.images)]
        result = subprocess.run([*command, "-o", str(output)], cwd=ROOT, capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(output.read_text(encoding="utf-8").startswith("<!doctype html>"))
        result = subprocess.run([*command, "-o", str(self.root / "out.png")], cwd=ROOT,
                                capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
