# -----------------------------------------------
# 🔸 StrangerMusic Project
# 🔹 Developed & Maintained by: Shashank Shukla (https://github.com/itzshukla)
# 📅 Copyright © 2022 – All Rights Reserved
#
# 📖 License:
# This source code is open for educational and non-commercial use ONLY.
# You are required to retain this credit in all copies or substantial portions of this file.
# Commercial use, redistribution, or removal of this notice is strictly prohibited
# without prior written permission from the author.
#
# ❤️ Made with dedication and love by ItzShukla
# -----------------------------------------------
import json
import os
import time
from motor.motor_asyncio import AsyncIOMotorClient
from config import MONGO_DB_URI
from ..logging import LOGGER

_LOCAL_DB_PATH = os.path.join(os.getcwd(), "cache", "local_db.json")


def _load_local_store() -> dict:
    try:
        if os.path.exists(_LOCAL_DB_PATH):
            with open(_LOCAL_DB_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
    except Exception:
        pass
    return {}


def _save_local_store(store: dict) -> None:
    try:
        os.makedirs(os.path.dirname(_LOCAL_DB_PATH), exist_ok=True)
        tmp = _LOCAL_DB_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(store, f, ensure_ascii=False, default=str)
        os.replace(tmp, _LOCAL_DB_PATH)
    except Exception:
        pass


class _FallbackResult:
    def __init__(self, deleted_count=0, modified_count=0, upserted_id=None):
        self.deleted_count = deleted_count
        self.modified_count = modified_count
        self.upserted_id = upserted_id


class _FallbackCursor:
    def __init__(self, docs):
        self._docs = list(docs)

    def sort(self, key_or_list=None, direction=1, *args, **kwargs):
        if isinstance(key_or_list, str):
            rev = direction < 0
            self._docs.sort(key=lambda d: (d.get(key_or_list) is not None, d.get(key_or_list)), reverse=rev)
        return self

    def limit(self, n):
        self._docs = self._docs[:n]
        return self

    async def to_list(self, length=None):
        return self._docs[:length] if length else list(self._docs)

    def __aiter__(self):
        self._iter = iter(self._docs)
        return self

    async def __anext__(self):
        try:
            return next(self._iter)
        except StopIteration:
            raise StopAsyncIteration


def _matches(doc, flt):
    if not flt:
        return True
    for k, v in flt.items():
        if isinstance(v, dict):
            val = doc.get(k)
            if "$gt" in v and not (val is not None and val > v["$gt"]):
                return False
            if "$lt" in v and not (val is not None and val < v["$lt"]):
                return False
            if "$in" in v and val not in v["$in"]:
                return False
            if "$exists" in v and (k in doc) != bool(v["$exists"]):
                return False
        elif doc.get(k) != v:
            return False
    return True


class ResilientCollection:
    def __init__(self, real_col, state, col_key: str):
        self._col = real_col
        self._state = state
        self._col_key = col_key
        self._mem = list(self._state["store"].get(col_key, []))
        self._subcols = {}

    def _persist(self):
        self._state["store"][self._col_key] = self._mem
        _save_local_store(self._state["store"])

    def __getitem__(self, name):
        if name not in self._subcols:
            sub_real = self._col[name] if self._col is not None else None
            self._subcols[name] = ResilientCollection(sub_real, self._state, f"{self._col_key}.{name}")
        return self._subcols[name]

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self.__getitem__(name)

    def _should_try_remote(self):
        if self._col is None:
            return False
        return (time.time() - self._state["last_fail"]) > 60.0

    def _mark_fail(self):
        self._state["last_fail"] = time.time()

    async def find_one(self, filter=None, *args, **kwargs):
        flt = filter if isinstance(filter, dict) else ({"_id": filter} if filter is not None else {})
        if self._should_try_remote():
            try:
                return await self._col.find_one(filter, *args, **kwargs)
            except Exception:
                self._mark_fail()
        for doc in self._mem:
            if _matches(doc, flt):
                return dict(doc)
        return None

    async def insert_one(self, document, *args, **kwargs):
        if self._should_try_remote():
            try:
                return await self._col.insert_one(document, *args, **kwargs)
            except Exception:
                self._mark_fail()
        self._mem.append(dict(document))
        self._persist()
        return _FallbackResult()

    async def update_one(self, filter, update, upsert=False, *args, **kwargs):
        if self._should_try_remote():
            try:
                return await self._col.update_one(filter, update, upsert=upsert, *args, **kwargs)
            except Exception:
                self._mark_fail()
        for doc in self._mem:
            if _matches(doc, filter):
                if "$set" in update:
                    doc.update(update["$set"])
                if "$inc" in update:
                    for k, v in update["$inc"].items():
                        doc[k] = doc.get(k, 0) + v
                if "$push" in update:
                    for k, v in update["$push"].items():
                        doc.setdefault(k, []).append(v)
                if "$pull" in update:
                    for k, v in update["$pull"].items():
                        if k in doc and isinstance(doc[k], list) and v in doc[k]:
                            doc[k].remove(v)
                self._persist()
                return _FallbackResult(modified_count=1)
        if upsert:
            new_doc = dict(filter)
            if "$set" in update:
                new_doc.update(update["$set"])
            if "$setOnInsert" in update:
                new_doc.update(update["$setOnInsert"])
            self._mem.append(new_doc)
            self._persist()
            return _FallbackResult(modified_count=1)
        return _FallbackResult()

    async def delete_one(self, filter, *args, **kwargs):
        if self._should_try_remote():
            try:
                return await self._col.delete_one(filter, *args, **kwargs)
            except Exception:
                self._mark_fail()
        for i, doc in enumerate(self._mem):
            if _matches(doc, filter):
                self._mem.pop(i)
                self._persist()
                return _FallbackResult(deleted_count=1)
        return _FallbackResult(deleted_count=0)

    async def delete_many(self, filter, *args, **kwargs):
        if self._should_try_remote():
            try:
                return await self._col.delete_many(filter, *args, **kwargs)
            except Exception:
                self._mark_fail()
        before = len(self._mem)
        self._mem = [d for d in self._mem if not _matches(d, filter)]
        if len(self._mem) != before:
            self._persist()
        return _FallbackResult(deleted_count=before - len(self._mem))

    async def count_documents(self, filter=None, *args, **kwargs):
        if self._should_try_remote():
            try:
                return await self._col.count_documents(filter or {}, *args, **kwargs)
            except Exception:
                self._mark_fail()
        return sum(1 for d in self._mem if _matches(d, filter or {}))

    def find(self, filter=None, *args, **kwargs):
        flt = filter or {}
        mem_docs = [dict(d) for d in self._mem if _matches(d, flt)]
        if self._should_try_remote():
            try:
                real_cursor = self._col.find(flt, *args, **kwargs)
                return _ResilientCursor(real_cursor, mem_docs, self._mark_fail)
            except Exception:
                self._mark_fail()
        return _FallbackCursor(mem_docs)


class _ResilientCursor:
    def __init__(self, real_cursor, mem_docs, on_fail):
        self._real = real_cursor
        self._mem_docs = mem_docs
        self._on_fail = on_fail
        self._use_mem = False

    def sort(self, key_or_list=None, direction=1, *args, **kwargs):
        if isinstance(key_or_list, str):
            rev = direction < 0
            self._mem_docs.sort(key=lambda d: (d.get(key_or_list) is not None, d.get(key_or_list)), reverse=rev)
        try:
            self._real = self._real.sort(key_or_list, direction, *args, **kwargs)
        except Exception:
            self._use_mem = True
        return self

    def limit(self, n):
        self._mem_docs = self._mem_docs[:n]
        try:
            self._real = self._real.limit(n)
        except Exception:
            self._use_mem = True
        return self

    async def to_list(self, length=None):
        if not self._use_mem:
            try:
                return await self._real.to_list(length=length)
            except Exception:
                self._on_fail()
                self._use_mem = True
        return self._mem_docs[:length] if length else list(self._mem_docs)

    def __aiter__(self):
        self._mem_iter = iter(self._mem_docs)
        if not self._use_mem:
            try:
                self._real_iter = self._real.__aiter__()
            except Exception:
                self._on_fail()
                self._use_mem = True
        return self

    async def __anext__(self):
        if not self._use_mem:
            try:
                return await self._real_iter.__anext__()
            except StopAsyncIteration:
                raise
            except Exception:
                self._on_fail()
                self._use_mem = True
        try:
            return next(self._mem_iter)
        except StopIteration:
            raise StopAsyncIteration


class ResilientDatabase:
    def __init__(self, real_db):
        self._db = real_db
        self._state = {"last_fail": 0.0, "store": _load_local_store()}
        self._cols = {}

    def __getattr__(self, name):
        if name not in self._cols:
            real_col = getattr(self._db, name) if self._db is not None else None
            self._cols[name] = ResilientCollection(real_col, self._state, name)
        return self._cols[name]

    def __getitem__(self, name):
        return self.__getattr__(name)


LOGGER(__name__).info("Connecting to your Mongo Database...")
try:
    _mongo_async_ = AsyncIOMotorClient(MONGO_DB_URI, serverSelectionTimeoutMS=2500) if MONGO_DB_URI else None
    mongodb = ResilientDatabase(_mongo_async_.Anon if _mongo_async_ is not None else None)
    LOGGER(__name__).info("Connected to your Mongo Database.")
except Exception:
    LOGGER(__name__).warning("Failed to initialize Mongo client; using local persistent fallback.")
    mongodb = ResilientDatabase(None)