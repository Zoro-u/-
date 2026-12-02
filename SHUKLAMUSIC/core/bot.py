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
#
# The same wrappers record outgoing replies so the private-chat watchdog in
# ``SHUKLAMUSIC.utils.respond_guard`` knows a handler already answered.
for _method_name in ("reply", "reply_text", "edit", "edit_text"):
    _orig_method = getattr(Message, _method_name, None)
    if _orig_method and not getattr(_orig_method, "_dwp_patched", False):
        def _make_dwp_wrapper(fn):
            async def _wrapped(self, *args, **kwargs):
                if "disable_web_page_preview" in kwargs:
                    dwp = kwargs.pop("disable_web_page_preview")
                    if dwp is not None and "link_preview_options" not in kwargs:
                        kwargs["link_preview_options"] = LinkPreviewOptions(is_disabled=bool(dwp))
                result = await fn(self, *args, **kwargs)
                try:
                    from SHUKLAMUSIC.utils.respond_guard import mark_replied
                    mark_replied(getattr(getattr(self, "chat", None), "id", None))
                except Exception:
                    pass
                return result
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
            import runtime_state

            runtime_state.update(
                status="online",
                error=None,
                bot=self.username,
                bot_id=self.id,
            )
        except Exception:
            pass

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

    @staticmethod
    def _startup_marker_path():
        from ..utils import startup_notice

        return startup_notice.marker_path()

    def _startup_cooldown_remaining(self, cooldown_seconds):
        """Seconds left before another startup notice may be posted.

        Delegates to :mod:`SHUKLAMUSIC.utils.startup_notice`; the marker is
        written only after a message was actually delivered, so a failed send
        never blocks the next attempt.
        """
        from ..utils import startup_notice

        return startup_notice.cooldown_remaining(
            self._startup_marker_path(), cooldown_seconds
        )

    async def notify_started_once(self, cooldown_seconds=600):
        """Post the "BOT STARTED" notice, at most once per cooldown.

        Delivery order: LOGGER_ID first, then OWNER_ID as a proof-of-life
        fallback when the log channel is misconfigured. The cooldown marker is
        only written after a successful send.
        """
        from datetime import datetime, timedelta, timezone

        from .mongo import mongodb

        remaining = self._startup_cooldown_remaining(cooldown_seconds)
        if remaining > 0:
            LOGGER(__name__).info(
                "Startup notification skipped: a startup message was already "
                f"delivered {int(cooldown_seconds - remaining)}s ago "
                f"(cooldown {int(cooldown_seconds)}s)."
            )
            return

        now = datetime.now(timezone.utc)
        claimed = None
        try:
            claimed = await mongodb.bot_startup_notifications.claim_cooldown(
                document_id="rosumi_bot_started",
                field="sent_at",
                timestamp=now,
                cutoff=now - timedelta(seconds=cooldown_seconds),
            )
        except Exception as error:
            LOGGER(__name__).info(
                "Startup cooldown check skipped (database unavailable: "
                f"{type(error).__name__}); continuing."
            )
        # claimed is None → MongoDB unavailable; the local marker already
        # guarantees we do not spam, so continue and send the notification.
        if claimed is False:
            LOGGER(__name__).info(
                "Startup notification suppressed by the cross-restart cooldown."
            )
            return

        text = (
            f"<u><b>» {self.mention} ʙᴏᴛ sᴛᴀʀᴛᴇᴅ :</b></u>\n\n"
            f"ɪᴅ : <code>{self.id}</code>\n"
            f"ɴᴀᴍᴇ : {self.name}\n"
            f"ᴜsᴇʀɴᴀᴍᴇ : @{self.username}"
        )

        targets = []
        if config.LOGGER_ID:
            targets.append(("LOGGER_ID", config.LOGGER_ID))
        if config.OWNER_ID and config.OWNER_ID != config.LOGGER_ID:
            targets.append(("OWNER_ID", config.OWNER_ID))

        if not targets:
            LOGGER(__name__).warning(
                "Neither LOGGER_ID nor OWNER_ID is configured; skipping the "
                "startup notification."
            )
            return

        delivered_to = None
        for label, chat_id in targets:
            try:
                await self.send_message(chat_id=chat_id, text=text)
            except (errors.ChannelInvalid, errors.PeerIdInvalid):
                LOGGER(__name__).warning(
                    f"Bot cannot access {label} ({chat_id}). Add the bot to that "
                    "chat as an admin so startup notifications can be delivered."
                )
            except Exception as ex:
                LOGGER(__name__).warning(
                    f"Could not send startup notification to {label} "
                    f"({chat_id}): {type(ex).__name__}: {ex}"
                )
            else:
                LOGGER(__name__).info(
                    f"Startup notification delivered to {label} ({chat_id})."
                )
                delivered_to = label
                break

        if delivered_to:
            from ..utils import startup_notice

            startup_notice.write_marker(self._startup_marker_path(), delivered_to)
            try:
                import runtime_state

                runtime_state.update(
                    startup_notice=delivered_to, startup_notice_at=now.isoformat()
                )
            except Exception:
                pass
        else:
            try:
                import runtime_state

                runtime_state.update(
                    startup_notice="failed",
                    startup_notice_error="Could not reach LOGGER_ID or OWNER_ID",
                )
            except Exception:
                pass

    async def stop(self):
        LOGGER(__name__).info("Stopping Bot...")
        await super().stop()
