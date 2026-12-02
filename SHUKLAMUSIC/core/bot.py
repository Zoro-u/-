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

import asyncio
import sys

# Optional uvloop
if sys.platform != "win32":
    try:
        import uvloop
        if not isinstance(asyncio.get_event_loop_policy(), uvloop.EventLoopPolicy):
            uvloop.install()
        try:
            asyncio.get_event_loop()
        except RuntimeError:
            asyncio.set_event_loop(uvloop.new_event_loop())
        print("✓ uvloop enabled")
    except ImportError:
        print("⚠ uvloop not installed, using default asyncio loop")

from pyrogram import Client, errors
from pyrogram.enums import ChatMemberStatus
from pyrogram.types import LinkPreviewOptions, Message
import config
from ..logging import LOGGER

# Compatibility shim for Kurigram 2.2+ where Message.reply/reply_text/edit/edit_text
# replaced `disable_web_page_preview` with `link_preview_options`.
for _method_name in ("reply", "reply_text", "edit", "edit_text"):
    _orig_method = getattr(Message, _method_name, None)
    if _orig_method and not getattr(_orig_method, "_dwp_patched", False):
        def _make_dwp_wrapper(fn):
            async def _wrapped(self, *args, **kwargs):
                if "disable_web_page_preview" in kwargs:
                    dwp = kwargs.pop("disable_web_page_preview")
                    if dwp is not None and "link_preview_options" not in kwargs:
                        kwargs["link_preview_options"] = LinkPreviewOptions(is_disabled=bool(dwp))
                return await fn(self, *args, **kwargs)
            _wrapped._dwp_patched = True
            return _wrapped
        setattr(Message, _method_name, _make_dwp_wrapper(_orig_method))


class SHUKLA(Client):
    def __init__(self):
        LOGGER(__name__).info("Starting Bot...")

        super().__init__(
            name="RosumiMusicBot",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            bot_token=config.BOT_TOKEN,
            in_memory=True,
            max_concurrent_transmissions=7,
        )

    async def start(self):
        await super().start()

        me = await self.get_me()

        self.id = me.id
        self.name = f"{me.first_name} {me.last_name or ''}".strip()
        self.username = me.username or "None"
        self.mention = me.mention

        try:
            member = await self.get_chat_member(
                config.LOGGER_ID,
                self.id
            )

            if member.status not in (
                ChatMemberStatus.ADMINISTRATOR,
                ChatMemberStatus.OWNER,
            ):
                LOGGER(__name__).warning(
                    "Bot is not an admin in LOGGER_ID; logger checks are skipped."
                )

        except Exception as ex:
            LOGGER(__name__).warning(
                f"Could not verify LOGGER_ID admin status: "
                f"{type(ex).__name__}: {ex}"
            )

        LOGGER(__name__).info(
            f"Music Bot Started Successfully as {self.name}"
        )

    async def notify_started_once(self, cooldown_seconds=600):
        """Notify the logger only after initialization, at most once per cooldown."""
        from datetime import datetime, timedelta, timezone

        from .mongo import mongodb

        now = datetime.now(timezone.utc)
        claimed = await mongodb.bot_startup_notifications.claim_cooldown(
            document_id="rosumi_bot_started",
            field="sent_at",
            timestamp=now,
            cutoff=now - timedelta(seconds=cooldown_seconds),
        )
        if claimed is None:
            LOGGER(__name__).warning(
                "Startup notification skipped because MongoDB is unavailable; "
                "the bot will continue running without risking duplicate alerts."
            )
            return
        if not claimed:
            LOGGER(__name__).info(
                "Startup notification suppressed by the cross-restart cooldown."
            )
            return

        try:
            await self.send_message(
                chat_id=config.LOGGER_ID,
                text=(
                    f"<u><b>» {self.mention} ʙᴏᴛ sᴛᴀʀᴛᴇᴅ :</b></u>\n\n"
                    f"ɪᴅ : <code>{self.id}</code>\n"
                    f"ɴᴀᴍᴇ : {self.name}\n"
                    f"ᴜsᴇʀɴᴀᴍᴇ : @{self.username}"
                ),
            )
        except (errors.ChannelInvalid, errors.PeerIdInvalid):
            LOGGER(__name__).warning(
                "Bot cannot access LOGGER_ID; startup notifications are disabled. "
                "Add the bot to the log group/channel to enable them."
            )
        except Exception as ex:
            LOGGER(__name__).warning(
                f"Could not send startup notification to LOGGER_ID: "
                f"{type(ex).__name__}: {ex}"
            )

    async def stop(self):
        LOGGER(__name__).info("Stopping Bot...")
        await super().stop()
