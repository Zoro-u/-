"""Startup robustness tests: env parsing and health-server port selection."""

import importlib
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


class ConfigIntParsingTests(unittest.TestCase):
    def test_empty_env_values_do_not_crash(self):
        with mock.patch.dict(
            os.environ,
            {
                "API_ID": "",
                "LOGGER_ID": "",
                "OWNER_ID": "",
                "VC_IDLE_LEAVE_SECONDS": "",
                "DURATION_LIMIT": "",
            },
            clear=False,
        ):
            import config

            config = importlib.reload(config)
            self.assertEqual(config.API_ID, 0)
            self.assertEqual(config.VC_IDLE_LEAVE_SECONDS, 300)
            self.assertEqual(config.LOGGER_ID, -1005738156199)

    def test_invalid_env_values_fall_back(self):
        with mock.patch.dict(
            os.environ,
            {"VC_IDLE_LEAVE_SECONDS": "not-a-number", "OWNER_ID": "abc"},
            clear=False,
        ):
            import config

            config = importlib.reload(config)
            self.assertEqual(config.VC_IDLE_LEAVE_SECONDS, 300)
            self.assertEqual(config.OWNER_ID, 8867347344)


class HealthPortTests(unittest.TestCase):
    def test_port_env_is_used(self):
        import run

        with mock.patch.dict(os.environ, {"PORT": "9099"}, clear=False):
            self.assertEqual(run._port(), 9099)

    def test_default_port_matches_replit_mapping(self):
        import run

        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(run._port(), 8080)


if __name__ == "__main__":
    unittest.main()
