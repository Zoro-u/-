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
from pyrogram import Client
import asyncio
import config
from ..logging import LOGGER
assistants = []
assistantids = []
assistant_ready = asyncio.Event()


async def _close_client(client):
    """Best-effort shutdown so a failed session never leaves a live connection."""
    if client is None:
        return
    for method_name in ("stop", "disconnect"):
        method = getattr(client, method_name, None)
        if method is None:
            continue
        try:
            result = method()
            if result is not None:
                await result
        except Exception:
            pass
        if not getattr(client, "is_connected", False):
            break


class Userbot(Client):
    def __init__(self):
        self.one = Client(
            name="SHUKLAAss1",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=str(config.STRING1),
            in_memory=True,
        )
        self.two = Client(
            name="SHUKLAAss2",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=str(config.STRING2),
            in_memory=True,
        )
        self.three = Client(
            name="SHUKLAAss3",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=str(config.STRING3),
            in_memory=True,
        )
        self.four = Client(
            name="SHUKLAAss4",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=str(config.STRING4),
            in_memory=True,
        )
        self.five = Client(
            name="SHUKLAAss5",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=str(config.STRING5),
            in_memory=True,
        )
        self.six = Client(
            name="SHUKLAAss6",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=str(config.STRING6),
            in_memory=True,
        )
        self.seven = Client(
            name="SHUKLAAss7",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=str(config.STRING7),
            in_memory=True,
        )

    async def _on_assistant_one_started(self):
        try:
            await self.one.join_chat("Hadesleague")
        except Exception:
            pass
        if 1 not in assistants:
            assistants.append(1)
        try:
            async for _ in self.one.get_dialogs(limit=50):
                pass
        except Exception:
            pass
        try:
            await self.one.send_message(config.LOGGER_ID, "✅ <b>Assistant Started &amp; Connected!</b>")
        except Exception as ex:
            LOGGER(__name__).warning(
                f"Assistant Account 1 could not send the startup message to LOGGER_ID ({ex}); "
                "continuing without the logger notification."
            )
        self.one.id = self.one.me.id
        self.one.name = self.one.me.mention
        self.one.username = self.one.me.username
        if self.one.id not in assistantids:
            assistantids.append(self.one.id)
        LOGGER(__name__).info(f"Assistant Started as {self.one.name}")

    async def start(self):
        LOGGER(__name__).info("Starting Assistants...")
        assistants.clear()
        assistantids.clear()
        candidates = []
        seen = set()

        def _push_candidate(raw_sess, source_label, slot=None):
            s = str(raw_sess or "").strip()
            if not s or s.lower() == "none" or len(s) < 100 or s in seen:
                return
            seen.add(s)
            candidates.append((s, source_label, slot))

        # 1. Newest session(s) saved via /gensession or /addsession or Bot Console
        try:
            from SHUKLAMUSIC.core.mongo import mongodb
            async for doc in mongodb.dynamic_sessions.find().sort("slot", -1):
                _push_candidate(doc.get("session"), f"dynamic_sessions#{doc.get('slot')}", doc.get("slot"))
        except Exception:
            pass

        # 2. Latest STRING_SESSION written to .env on disk
        try:
            from dotenv import dotenv_values
            env_disk = dotenv_values(".env")
            _push_candidate(env_disk.get("STRING_SESSION"), ".env")
        except Exception:
            pass

        # 3. Process environment / config.STRING1
        _push_candidate(config.STRING1, "config.STRING1")

        started_one = False
        for sess_str, src_label, slot in candidates:
            try:
                self.one = Client(
                    name="SHUKLAAss1",
                    api_id=config.API_ID,
                    api_hash=config.API_HASH,
                    session_string=sess_str,
                    in_memory=True,
                )
                await self.one.start()
                config.STRING1 = sess_str
                await self._on_assistant_one_started()
                LOGGER(__name__).info(f"Assistant 1 connected using {src_label}")
                started_one = True
                break
            except Exception as ex:
                err_name = type(ex).__name__
                LOGGER(__name__).error(
                    f"Assistant Account 1 candidate ({src_label}) failed ({err_name}: {ex})"
                )
                # Pyrogram may have connected before raising (notably during a
                # duplicate-auth-key response). Always close that candidate
                # before trying another session, otherwise the next candidate
                # can race the old connection in the same process.
                await _close_client(self.one)
                if slot is not None and any(
                    k in f"{err_name} {ex}".upper()
                    for k in ("DUPLICATED", "REVOKED", "UNREGISTERED", "DEACTIVATED", "EXPIRED")
                ):
                    try:
                        from SHUKLAMUSIC.core.mongo import mongodb
                        await mongodb.dynamic_sessions.delete_one({"slot": slot})
                    except Exception:
                        pass

        if not started_one:
            LOGGER(__name__).error(
                "Continuing bot startup without Assistant 1 (use /gensession, /addsession, or paste STRING_SESSION in Bot Console / Bot DM)."
            )

        if config.STRING2:
            try:
                await self.two.start()
                try:
                    await self.two.join_chat("Hadesleague")
                except:
                    pass
                assistants.append(2)
                try:
                    await self.two.send_message(config.LOGGER_ID, "Assistant Started")
                except:
                    LOGGER(__name__).warning(
                        "Assistant Account 2 could not send the startup message to LOGGER_ID; "
                        "continuing without the logger notification."
                    )
                self.two.id = self.two.me.id
                self.two.name = self.two.me.mention
                self.two.username = self.two.me.username
                assistantids.append(self.two.id)
                LOGGER(__name__).info(f"Assistant Two Started as {self.two.name}")
            except Exception as ex:
                LOGGER(__name__).error(f"Assistant Account 2 failed to start: {ex}")

        if config.STRING3:
            try:
                await self.three.start()
            except Exception as ex:
                LOGGER(__name__).error(f"Assistant Account 3 failed to start: {type(ex).__name__}: {ex}")
                assistant_ready.set()
                return
            try:
                await self.three.join_chat("Hadesleague")
                await self.three.join_chat("Hadesleague")
            except:
                pass
            assistants.append(3)
            try:
                await self.three.send_message(config.LOGGER_ID, "Assistant Started")
            except:
                LOGGER(__name__).warning(
                    "Assistant Account 3 could not send the startup message to LOGGER_ID; "
                    "continuing without the logger notification."
                )
            self.three.id = self.three.me.id
            self.three.name = self.three.me.mention
            self.three.username = self.three.me.username
            assistantids.append(self.three.id)
            LOGGER(__name__).info(f"Assistant Three Started as {self.three.name}")

        if config.STRING4:
            try:
                await self.four.start()
            except Exception as ex:
                LOGGER(__name__).error(f"Assistant Account 4 failed to start: {type(ex).__name__}: {ex}")
                assistant_ready.set()
                return
            try:
                await self.four.join_chat("Hadesleague")
                await self.four.join_chat("Hadesleague")
            except:
                pass
            assistants.append(4)
            try:
                await self.four.send_message(config.LOGGER_ID, "Assistant Started")
            except:
                LOGGER(__name__).warning(
                    "Assistant Account 4 could not send the startup message to LOGGER_ID; "
                    "continuing without the logger notification."
                )
            self.four.id = self.four.me.id
            self.four.name = self.four.me.mention
            self.four.username = self.four.me.username
            assistantids.append(self.four.id)
            LOGGER(__name__).info(f"Assistant Four Started as {self.four.name}")

        if config.STRING5:
            try:
                await self.five.start()
            except Exception as ex:
                LOGGER(__name__).error(f"Assistant Account 5 failed to start: {type(ex).__name__}: {ex}")
                assistant_ready.set()
                return
            try:
                await self.five.join_chat("Hadesleague")
                await self.five.join_chat("Hadesleague")
            except:
                pass
            assistants.append(5)
            try:
                await self.five.send_message(config.LOGGER_ID, "Assistant Started")
            except:
                LOGGER(__name__).warning(
                    "Assistant Account 5 could not send the startup message to LOGGER_ID; "
                    "continuing without the logger notification."
                )
            self.five.id = self.five.me.id
            self.five.name = self.five.me.mention
            self.five.username = self.five.me.username
            assistantids.append(self.five.id)
            LOGGER(__name__).info(f"Assistant Five Started as {self.five.name}")

        if config.STRING6:
            try:
                await self.six.start()
            except Exception as ex:
                LOGGER(__name__).error(f"Assistant Account 6 failed to start: {type(ex).__name__}: {ex}")
                assistant_ready.set()
                return
            try:
                await self.six.join_chat("Hadesleague")
            except:
                pass
            assistants.append(6)
            try:
                await self.six.send_message(config.LOGGER_ID, "Assistant Started")
            except:
                LOGGER(__name__).warning(
                    "Assistant Account 6 could not send the startup message to LOGGER_ID; "
                    "continuing without the logger notification."
                )
            self.six.id = self.six.me.id
            self.six.name = self.six.me.mention
            self.six.username = self.six.me.username
            assistantids.append(self.six.id)
            LOGGER(__name__).info(f"Assistant Six Started as {self.six.name}")

        if config.STRING7:
            try:
                await self.seven.start()
            except Exception as ex:
                LOGGER(__name__).error(f"Assistant Account 7 failed to start: {type(ex).__name__}: {ex}")
                assistant_ready.set()
                return
            try:
                await self.seven.join_chat("Hadesleague")
            except:
                pass
            assistants.append(7)
            try:
                await self.seven.send_message(config.LOGGER_ID, "Assistant Started")
            except:
                LOGGER(__name__).warning(
                    "Assistant Account 7 could not send the startup message to LOGGER_ID; "
                    "continuing without the logger notification."
                )
            self.seven.id = self.seven.me.id
            self.seven.name = self.seven.me.mention
            self.seven.username = self.seven.me.username
            assistantids.append(self.seven.id)
            LOGGER(__name__).info(f"Assistant Seven Started as {self.seven.name}")

        assistant_ready.set()

    async def stop(self):
        LOGGER(__name__).info(f"Stopping Assistants...")
        for client in (
            self.one, self.two, self.three, self.four,
            self.five, self.six, self.seven,
        ):
            await _close_client(client)
