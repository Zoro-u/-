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


def _save_bot_session_to_env(token_prefix: str, session_str: str):
    import os
    env_path = os.path.join(os.getcwd(), ".env")
    try:
        lines = []
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                lines = f.read().splitlines()
        new_lines = [
            l for l in lines
            if not l.strip().startswith("BOT_SESSION_STRING=")
            and not l.strip().startswith("BOT_SESSION_PREFIX=")
        ]
        new_lines.append(f"BOT_SESSION_PREFIX={token_prefix}")
        new_lines.append(f"BOT_SESSION_STRING={session_str}")
        with open(env_path, "w", encoding="utf-8") as f:
            f.write("\n".join(new_lines) + "\n")
    except Exception:
        pass


class SHUKLA(Client):
    def __init__(self):
        import os
        LOGGER(__name__).info("Starting Bot...")
        token = config.BOT_TOKEN or ""
        token_prefix = token[:16]
        saved_prefix = os.environ.get("BOT_SESSION_PREFIX", "")
        saved_session = os.environ.get("BOT_SESSION_STRING", "")

        if saved_session and saved_prefix == token_prefix:
            super().__init__(
                name="BaddieMusicBot",
                api_id=config.API_ID,
                api_hash=config.API_HASH,
                session_string=saved_session,
                in_memory=True,
                max_concurrent_transmissions=7,
            )
        else:
            super().__init__(
                name="BaddieMusicBot",
                api_id=config.API_ID,
                api_hash=config.API_HASH,
                bot_token=config.BOT_TOKEN,
                in_memory=True,
                max_concurrent_transmissions=7,
            )

    async def start(self):
        import os
        await super().start()
        try:
            token = config.BOT_TOKEN or ""
            token_prefix = token[:16]
            if os.environ.get("BOT_SESSION_PREFIX") != token_prefix:
                exported = await self.export_session_string()
                if exported:
                    os.environ["BOT_SESSION_PREFIX"] = token_prefix
                    os.environ["BOT_SESSION_STRING"] = exported
                    _save_bot_session_to_env(token_prefix, exported)
        except Exception:
            pass

        me = await self.get_me()

        self.id = me.id
        self.name = f"{me.first_name} {me.last_name or ''}".strip()
        self.username = me.username or "None"
        self.mention = me.mention
        self.startup_log_sent = False

        startup_text = (
            f"<u><b>» {self.mention} ʙᴏᴛ sᴛᴀʀᴛᴇᴅ :</b></u>\n\n"
            f"ɪᴅ : <code>{self.id}</code>\n"
            f"ɴᴀᴍᴇ : {self.name}\n"
            f"ᴜsᴇʀɴᴀᴍᴇ : @{self.username}"
        )

        try:
            await self.send_message(
                chat_id=config.LOGGER_ID,
                text=startup_text,
            )
            self.startup_log_sent = True

        except (errors.ChannelInvalid, errors.PeerIdInvalid):
            LOGGER(__name__).warning(
                "Bot peer cache does not have LOGGER_ID yet; will retry via Assistant after userbot starts."
            )

        except Exception as ex:
            LOGGER(__name__).warning(
                f"Could not send startup notification to LOGGER_ID: "
                f"{type(ex).__name__}: {ex}"
            )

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

    async def stop(self):
        LOGGER(__name__).info("Stopping Bot...")
        await super().stop()
