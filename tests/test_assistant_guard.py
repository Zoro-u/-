"""The empty-assistant-list crash must become a clear error, not an IndexError."""

import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class AssistantGuardTests(unittest.IsolatedAsyncioTestCase):
    async def test_set_assistant_raises_clear_error_when_no_assistant(self):
        from SHUKLAMUSIC.core import userbot
        from SHUKLAMUSIC.utils import database

        original = list(userbot.assistants)
        userbot.assistants.clear()
        try:
            with self.assertRaises(database.AssistantUnavailable) as ctx:
                await database.set_assistant(-100123)
            self.assertIn("STRING_SESSION", str(ctx.exception))
        finally:
            userbot.assistants.extend(original)

    async def test_set_calls_assistant_raises_clear_error_when_no_assistant(self):
        from SHUKLAMUSIC.core import userbot
        from SHUKLAMUSIC.utils import database

        original = list(userbot.assistants)
        userbot.assistants.clear()
        try:
            with self.assertRaises(database.AssistantUnavailable):
                await database.set_calls_assistant(-100123)
        finally:
            userbot.assistants.extend(original)


if __name__ == "__main__":
    unittest.main()
