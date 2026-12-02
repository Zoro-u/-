"""Tests for the file-based startup-notice cooldown marker."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from SHUKLAMUSIC.utils import startup_notice  # noqa: E402


class StartupMarkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "last_start.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_marker_allows_sending(self):
        self.assertEqual(startup_notice.cooldown_remaining(self.path, 600), 0.0)

    def test_marker_without_sent_flag_is_ignored(self):
        # Old builds wrote {"sent_at": ...} before attempting the send. That
        # poisoned marker must not silence the bot.
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write('{"sent_at": 9999999999}')
        self.assertEqual(startup_notice.cooldown_remaining(self.path, 600), 0.0)

    def test_successful_marker_blocks_until_cooldown_expires(self):
        startup_notice.write_marker(self.path, "LOGGER_ID", now=1000.0)
        self.assertGreater(
            startup_notice.cooldown_remaining(self.path, 600, now=1100.0), 0.0
        )
        self.assertEqual(
            startup_notice.cooldown_remaining(self.path, 600, now=1600.0), 0.0
        )

    def test_write_marker_records_destination(self):
        payload = startup_notice.write_marker(self.path, "OWNER_ID", now=5.0)
        self.assertTrue(payload["sent"])
        self.assertEqual(payload["delivered_to"], "OWNER_ID")
        self.assertEqual(
            startup_notice.read_marker(self.path)["delivered_to"], "OWNER_ID"
        )

    def test_corrupt_marker_is_treated_as_missing(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("not json")
        self.assertEqual(startup_notice.read_marker(self.path), {})
        self.assertEqual(startup_notice.cooldown_remaining(self.path, 600), 0.0)


if __name__ == "__main__":
    unittest.main()
