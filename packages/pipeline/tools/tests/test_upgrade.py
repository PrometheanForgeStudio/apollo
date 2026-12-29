"""Upgrade guidance: version parsing and minimum comparison."""

import unittest

from tools.core.cli.upgrade import _parse_version, _version_ok, UPGRADE_MINIMUMS


class ParseVersionTest(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(_parse_version("4.7.2"), (4, 7, 2))

    def test_with_suffix(self):
        self.assertEqual(_parse_version("4.7.2.stable.official.ed1daf0bf"), (4, 7, 2))

    def test_with_v_prefix(self):
        self.assertEqual(_parse_version("v26.14.0"), (26, 14, 0))

    def test_single_part(self):
        self.assertEqual(_parse_version("3"), (3,))

    def test_none_when_no_digits(self):
        self.assertIsNone(_parse_version("no version here"))

    def test_picks_first_dotted_group(self):
        self.assertEqual(_parse_version("Blender 5.3.0 build date..."), (5, 3, 0))


class VersionOkTest(unittest.TestCase):
    def test_meets_minimum(self):
        self.assertTrue(_version_ok((5, 3, 0), (4, 2, 0)))

    def test_equal_is_ok(self):
        self.assertTrue(_version_ok((4, 2, 0), (4, 2, 0)))

    def test_below_minimum(self):
        self.assertFalse(_version_ok((4, 1, 0), (4, 2, 0)))

    def test_none_installed_fails(self):
        self.assertFalse(_version_ok(None, (4, 2, 0)))

    def test_no_minimum_passes_when_installed(self):
        self.assertTrue(_version_ok((9, 1, 0), None))

    def test_no_minimum_fails_when_not_installed(self):
        self.assertFalse(_version_ok(None, None))


class MinimumsTest(unittest.TestCase):
    def test_minimums_match_development_doc(self):
        # These must stay in sync with docs/DEVELOPMENT.md §1.
        self.assertEqual(UPGRADE_MINIMUMS["node"], ("20.0.0", "Node.js runtime for the web app"))
        self.assertEqual(UPGRADE_MINIMUMS["python"], ("3.11.0", "Python runtime for the backend tools"))
        self.assertEqual(UPGRADE_MINIMUMS["blender"], ("4.2.0", "Blender headless for processing and rigging"))
        self.assertEqual(UPGRADE_MINIMUMS["godot"], ("4.3.0", "Godot headless for the import check"))
        self.assertEqual(UPGRADE_MINIMUMS["ffmpeg"], (None, "ffmpeg/ffprobe for audio processing"))
