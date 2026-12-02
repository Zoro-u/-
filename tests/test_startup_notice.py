"""Regression tests for the cross-process startup-notification cooldown."""

import asyncio
import importlib.util
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


class _UpdateResult:
    def __init__(self, modified_count=0):
        self.modified_count = modified_count


class _DuplicateKeyError(Exception):
    code = 11000


class _FakeMongoCollection:
    def __init__(self):
        self.documents = {}
        self.lock = asyncio.Lock()

    async def update_one(self, query, update):
        await asyncio.sleep(0)
        async with self.lock:
            doc = self.documents.get(query["_id"])
            cutoff = query["sent_at"]["$lt"]
            if doc is not None and doc["sent_at"] < cutoff:
                doc.update(update["$set"])
                return _UpdateResult(modified_count=1)
            return _UpdateResult()

    async def find_one(self, query):
        await asyncio.sleep(0)
        doc = self.documents.get(query["_id"])
        return dict(doc) if doc is not None else None

    async def insert_one(self, document):
        await asyncio.sleep(0)
        async with self.lock:
            if document["_id"] in self.documents:
                raise _DuplicateKeyError("duplicate _id")
            self.documents[document["_id"]] = dict(document)


class StartupNoticeCooldownTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        # Load the production collection wrapper with lightweight import stubs so
        # these tests do not need credentials, a live database, or Telegram.
        fake_root = types.ModuleType("SHUKLAMUSIC")
        fake_root.__path__ = [str(ROOT / "SHUKLAMUSIC")]
        fake_core = types.ModuleType("SHUKLAMUSIC.core")
        fake_core.__path__ = [str(ROOT / "SHUKLAMUSIC" / "core")]
        fake_logging = types.ModuleType("SHUKLAMUSIC.logging")
        fake_logging.LOGGER = lambda _name: types.SimpleNamespace(info=lambda *_: None)
        fake_config = types.ModuleType("config")
        fake_config.MONGO_DB_URI = ""
        fake_motor = types.ModuleType("motor")
        fake_motor_motor = types.ModuleType("motor.motor_asyncio")
        fake_motor_motor.AsyncIOMotorClient = lambda *_args, **_kwargs: None
        cls.module_stubs = patch.dict(
            sys.modules,
            {
                "SHUKLAMUSIC": fake_root,
                "SHUKLAMUSIC.core": fake_core,
                "SHUKLAMUSIC.logging": fake_logging,
                "config": fake_config,
                "motor": fake_motor,
                "motor.motor_asyncio": fake_motor_motor,
            },
        )
        cls.module_stubs.start()
        module_path = ROOT / "SHUKLAMUSIC" / "core" / "mongo.py"
        spec = importlib.util.spec_from_file_location(
            "SHUKLAMUSIC.core.mongo_test", module_path
        )
        cls.mongo_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.mongo_module)

    @classmethod
    def tearDownClass(cls):
        cls.module_stubs.stop()

    async def test_only_one_of_parallel_launches_claims_the_notice(self):
        remote = _FakeMongoCollection()
        collection = self.mongo_module.ResilientCollection(remote, {"last_fail": 0.0})
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(minutes=10)

        claims = await asyncio.gather(
            collection.claim_cooldown("startup", "sent_at", now, cutoff),
            collection.claim_cooldown("startup", "sent_at", now, cutoff),
        )

        self.assertEqual(sorted(claims), [False, True])
        self.assertEqual(len(remote.documents), 1)

    async def test_recent_notice_is_suppressed_and_expired_notice_can_be_claimed(self):
        remote = _FakeMongoCollection()
        old = datetime.now(timezone.utc) - timedelta(minutes=11)
        remote.documents["startup"] = {"_id": "startup", "sent_at": old}
        collection = self.mongo_module.ResilientCollection(remote, {"last_fail": 0.0})
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(minutes=10)

        self.assertTrue(
            await collection.claim_cooldown("startup", "sent_at", now, cutoff)
        )
        self.assertFalse(
            await collection.claim_cooldown(
                "startup", "sent_at", now + timedelta(seconds=1), cutoff
            )
        )

    async def test_mongo_failure_returns_unavailable_instead_of_claiming_in_memory(self):
        class UnavailableCollection(_FakeMongoCollection):
            async def update_one(self, *_args, **_kwargs):
                raise TimeoutError("Mongo unavailable")

        collection = self.mongo_module.ResilientCollection(
            UnavailableCollection(), {"last_fail": 0.0}
        )
        now = datetime.now(timezone.utc)

        self.assertIsNone(
            await collection.claim_cooldown(
                "startup", "sent_at", now, now - timedelta(minutes=10)
            )
        )
        self.assertGreater(collection._state["last_fail"], 0)


if __name__ == "__main__":
    unittest.main()
