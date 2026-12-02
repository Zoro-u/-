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
import config
from ..logging import LOGGER

assistants = []
assistantids = []


class Userbot(Client):
    def __init__(self):
        self.one = Client(
            name="SHUKLAAss1",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=str(config.STRING1),
        )
        self.two = Client(
            name="SHUKLAAss2",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=str(config.STRING2),
        )
        self.three = Client(
            name="SHUKLAAss3",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=str(config.STRING3),
        )
        self.four = Client(
            name="SHUKLAAss4",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=str(config.STRING4),
        )
        self.five = Client(
            name="SHUKLAAss5",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=str(config.STRING5),
        )
        self.six = Client(
            name="SHUKLAAss6",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=str(config.STRING6),
        )
        self.seven = Client(
            name="SHUKLAAss7",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=str(config.STRING7),
        )

    async def _start_assistant(self, slot, client):
        """Start one assistant without allowing its failure to stop the bot."""
        try:
            await client.start()
            me = getattr(client, "me", None) or await client.get_me()
            client.id = me.id
            client.name = me.mention
            client.username = me.username
        except Exception as exc:
            detail = str(exc).strip()[:200]
            LOGGER(__name__).warning(
                f"Assistant account {slot} failed to start "
                f"({type(exc).__name__}: {detail}). "
                "If this says AuthKeyUnregistered/Unauthorized, generate a new "
                "STRING_SESSION from the assistant account."
            )
            try:
                await client.stop()
            except Exception:
                pass
            return False

        if slot not in assistants:
            assistants.append(slot)
        if client.id not in assistantids:
            assistantids.append(client.id)

        try:
            await client.join_chat("DarkParadiseXNetwork")
        except Exception:
            pass
        try:
            await client.send_message(config.LOGGER_ID, "Assistant Started")
        except Exception:
            LOGGER(__name__).warning(
                f"Assistant account {slot} could not send its LOGGER_ID notice; "
                "continuing without that notice."
            )
        LOGGER(__name__).info(f"Assistant {slot} started as {client.name}")
        return True

    async def start(self):
        LOGGER(__name__).info("Starting Assistants...")
        assistants.clear()
        assistantids.clear()
        configured = [
            (1, self.one, config.STRING1),
            (2, self.two, config.STRING2),
            (3, self.three, config.STRING3),
            (4, self.four, config.STRING4),
            (5, self.five, config.STRING5),
            (6, self.six, config.STRING6),
            (7, self.seven, config.STRING7),
        ]
        for slot, client, session in configured:
            if session:
                await self._start_assistant(slot, client)
            else:
                LOGGER(__name__).info(
                    f"Assistant slot {slot} is not configured (no session string)."
                )

        if not assistants:
            LOGGER(__name__).warning(
                "No assistant session is online. The Telegram bot will remain available, "
                "but voice-chat playback requires at least one valid STRING_SESSION."
            )

    async def stop(self):
        LOGGER(__name__).info("Stopping Assistants...")
        configured = [
            (1, self.one, config.STRING1),
            (2, self.two, config.STRING2),
            (3, self.three, config.STRING3),
            (4, self.four, config.STRING4),
            (5, self.five, config.STRING5),
            (6, self.six, config.STRING6),
            (7, self.seven, config.STRING7),
        ]
        for slot, client, session in configured:
            if not session or not getattr(client, "is_connected", False):
                continue
            try:
                await client.stop()
            except Exception as exc:
                LOGGER(__name__).warning(
                    f"Assistant account {slot} could not be stopped "
                    f"({type(exc).__name__}); continuing cleanup."
                )
        assistants.clear()
        assistantids.clear()
