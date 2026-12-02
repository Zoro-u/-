"""Regression tests for isolating invalid assistant-session startup failures."""

import importlib.util
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


class _Logger:
    def info(self, *_args, **_kwargs):
        pass

    def warning(self, *_args, **_kwargs):
        pass


class _FakeClient:
    def __init__(self, *, failure=None, user_id=100):
        self.failure = failure
        self.started = False
        self.stopped = False
        self.is_connected = False
        self.me = SimpleNamespace(
            id=user_id,
            mention=f"@assistant{user_id}",
            username=f"assistant{user_id}",
        )
        self.id = None

    async def start(self):
        if self.failure:
            raise self.failure
        self.started = True
        self.is_connected = True

    async def get_me(self):
        return self.me

    async def stop(self):
        self.stopped = True
        self.is_connected = False

    async def join_chat(self, _chat):
        pass

    async def send_message(self, *_args, **_kwargs):
        pass


class AssistantStartupTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        fake_root = types.ModuleType("SHUKLAMUSIC")
        fake_root.__path__ = [str(ROOT / "SHUKLAMUSIC")]
        fake_core = types.ModuleType("SHUKLAMUSIC.core")
        fake_core.__path__ = [str(ROOT / "SHUKLAMUSIC" / "core")]
        fake_logging = types.ModuleType("SHUKLAMUSIC.logging")
        fake_logging.LOGGER = lambda _name: _Logger()
        fake_config = types.ModuleType("config")
        fake_config.API_ID = 1
        fake_config.API_HASH = "test-hash"
        fake_config.LOGGER_ID = -100
        for slot in range(1, 8):
            setattr(fake_config, f"STRING{slot}", "invalid-session" if slot == 1 else "")
        fake_pyrogram = types.ModuleType("pyrogram")
        fake_pyrogram.Client = type("Client", (), {})
        cls.module_stubs = patch.dict(
            sys.modules,
            {
                "SHUKLAMUSIC": fake_root,
                "SHUKLAMUSIC.core": fake_core,
                "SHUKLAMUSIC.logging": fake_logging,
                "config": fake_config,
                "pyrogram": fake_pyrogram,
            },
        )
        cls.module_stubs.start()
        module_path = ROOT / "SHUKLAMUSIC" / "core" / "userbot.py"
        spec = importlib.util.spec_from_file_location(
            "SHUKLAMUSIC.core.userbot_test", module_path
        )
        cls.userbot_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.userbot_module)

    @classmethod
    def tearDownClass(cls):
        cls.module_stubs.stop()

    async def test_invalid_session_does_not_abort_remaining_assistant_startup(self):
        bot = self.userbot_module.Userbot.__new__(self.userbot_module.Userbot)
        invalid_client = _FakeClient(failure=RuntimeError("bad session"), user_id=101)
        valid_client = _FakeClient(user_id=202)
        bot.one = invalid_client
        bot.two = valid_client
        bot.three = _FakeClient(user_id=303)
        bot.four = _FakeClient(user_id=404)
        bot.five = _FakeClient(user_id=505)
        bot.six = _FakeClient(user_id=606)
        bot.seven = _FakeClient(user_id=707)

        # Configure the second session for this test, leaving the others empty.
        self.userbot_module.config.STRING2 = "valid-session"
        await bot.start()

        self.assertTrue(invalid_client.stopped)
        self.assertTrue(valid_client.started)
        self.assertEqual(self.userbot_module.assistants, [2])
        self.assertEqual(self.userbot_module.assistantids, [202])

    async def test_no_valid_sessions_returns_without_raising(self):
        bot = self.userbot_module.Userbot.__new__(self.userbot_module.Userbot)
        clients = [_FakeClient(failure=RuntimeError("bad session")) for _ in range(7)]
        for slot, client in enumerate(clients, start=1):
            setattr(bot, ["one", "two", "three", "four", "five", "six", "seven"][slot - 1], client)
            setattr(self.userbot_module.config, f"STRING{slot}", "invalid-session")

        await bot.start()

        self.assertEqual(self.userbot_module.assistants, [])
        self.assertEqual(self.userbot_module.assistantids, [])


if __name__ == "__main__":
    unittest.main()
