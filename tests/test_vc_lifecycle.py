"""Regression tests for voice-chat presence detection and idle-leave policy."""

import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _load_module(name, relative_path):
    path = ROOT / relative_path
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


presence = _load_module("vc_presence_helpers", "SHUKLAMUSIC/utils/stream/presence.py")
lifecycle = _load_module(
    "vc_lifecycle_helpers", "SHUKLAMUSIC/utils/stream/lifecycle.py"
)


class PresenceTests(unittest.TestCase):
    def test_int_key_matches_same_chat(self):
        self.assertTrue(presence.chat_in_calls({-1001234567890: object()}, -1001234567890))

    def test_string_key_matches_int_chat(self):
        self.assertTrue(presence.chat_in_calls({"-1001234567890": object()}, -1001234567890))

    def test_missing_chat_is_not_connected(self):
        self.assertFalse(presence.chat_in_calls({-100999: object()}, -1001234567890))

    def test_empty_and_none_call_lists_are_not_connected(self):
        self.assertFalse(presence.chat_in_calls({}, -1001234567890))
        self.assertFalse(presence.chat_in_calls(None, -1001234567890))

    def test_garbage_keys_do_not_match(self):
        self.assertFalse(presence.chat_in_calls({None: object(), "": object()}, -1001))


class IdleDelayTests(unittest.TestCase):
    def test_default_keeps_assistant_in_call(self):
        self.assertEqual(lifecycle.resolve_idle_delay(300), 300)

    def test_zero_means_leave_immediately(self):
        self.assertEqual(lifecycle.resolve_idle_delay(0), 0)

    def test_legacy_flag_forces_immediate_leave(self):
        self.assertEqual(lifecycle.resolve_idle_delay(300, True), 0)

    def test_negative_and_invalid_values_are_clamped(self):
        self.assertEqual(lifecycle.resolve_idle_delay(-10), 0)
        self.assertEqual(lifecycle.resolve_idle_delay("not-a-number"), 0)
        self.assertEqual(lifecycle.resolve_idle_delay(None), 0)


if __name__ == "__main__":
    unittest.main()
