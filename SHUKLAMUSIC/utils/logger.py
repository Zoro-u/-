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
import html
import traceback

from pyrogram.enums import ParseMode

from SHUKLAMUSIC import LOGGER, app
from SHUKLAMUSIC.utils.database import is_on_off
from config import LOGGER_ID


def _esc(value) -> str:
    """HTML-escape any value so a weird title/username can never break the log."""
    if value is None:
        return "None"
    return html.escape(str(value), quote=False)


def _query_of(message) -> str:
    """Safely extract the text/query that followed the command."""
    text = getattr(message, "text", None) or getattr(message, "caption", None) or ""
    parts = text.split(None, 1)
    if len(parts) > 1 and parts[1].strip():
        return parts[1].strip()
    # No argument (bare /play, /skip, ...) → show the command itself
    return parts[0].strip() if parts else "(no text)"


async def _send_log(text: str) -> bool:
    """Send an HTML log to LOGGER_ID. Never raises."""
    if not LOGGER_ID:
        return False
    try:
        await app.send_message(
            chat_id=LOGGER_ID,
            text=text,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        return True
    except Exception as e:  # noqa: BLE001 - logging must never crash the bot
        LOGGER(__name__).warning(f"[logger] could not deliver log message: {e}")
        return False


async def play_logs(message, streamtype):
    """Log a play/vplay action to the log channel (if logger is enabled)."""
    try:
        if not await is_on_off(2):
            return
        if message is None:
            return

        chat = getattr(message, "chat", None)
        user = getattr(message, "from_user", None)

        chat_id = getattr(chat, "id", "Unknown")
        chat_title = _esc(getattr(chat, "title", None) or getattr(chat, "first_name", None))
        chat_username = getattr(chat, "username", None)
        chat_user = f"@{chat_username}" if chat_username else "None"

        if user is not None:
            user_id = getattr(user, "id", "Unknown")
            try:
                user_mention = user.mention
            except Exception:
                user_mention = _esc(getattr(user, "first_name", "Unknown"))
            user_username = getattr(user, "username", None)
            user_user = f"@{user_username}" if user_username else "None"
        else:
            # Channel posts / anonymous admins have no from_user
            sender_chat = getattr(message, "sender_chat", None)
            user_id = getattr(sender_chat, "id", "Unknown")
            user_mention = _esc(getattr(sender_chat, "title", "Anonymous"))
            user_user = "None"

        logger_text = (
            f"<b>{app.mention} ᴘʟᴀʏ ʟᴏɢ</b>\n\n"
            f"<b>ᴄʜᴀᴛ ɪᴅ :</b> <code>{_esc(chat_id)}</code>\n"
            f"<b>ᴄʜᴀᴛ ɴᴀᴍᴇ :</b> {chat_title}\n"
            f"<b>ᴄʜᴀᴛ ᴜsᴇʀɴᴀᴍᴇ :</b> {_esc(chat_user)}\n\n"
            f"<b>ᴜsᴇʀ ɪᴅ :</b> <code>{_esc(user_id)}</code>\n"
            f"<b>ɴᴀᴍᴇ :</b> {user_mention}\n"
            f"<b>ᴜsᴇʀɴᴀᴍᴇ :</b> {_esc(user_user)}\n\n"
            f"<b>ǫᴜᴇʀʏ :</b> {_esc(_query_of(message))}\n"
            f"<b>sᴛʀᴇᴀᴍᴛʏᴘᴇ :</b> {_esc(streamtype)}"
        )

        if chat_id != LOGGER_ID:
            await _send_log(logger_text)
    except Exception as e:  # noqa: BLE001
        LOGGER(__name__).warning(f"[play_logs] failed: {e}")


async def action_logs(message, action: str, detail: str = ""):
    """Generic action logger: settings changes, downloads, autoplay, chatbot...

    Usage:
        await action_logs(message, "⚙️ SETTINGS", "autoplay → ON")
    """
    try:
        if not await is_on_off(2):
            return
        if message is None:
            return

        chat = getattr(message, "chat", None)
        user = getattr(message, "from_user", None)

        chat_id = getattr(chat, "id", "Unknown")
        chat_title = _esc(getattr(chat, "title", None) or getattr(chat, "first_name", None))
        chat_username = getattr(chat, "username", None)
        chat_user = f"@{chat_username}" if chat_username else "None"

        if user is not None:
            user_id = getattr(user, "id", "Unknown")
            try:
                user_mention = user.mention
            except Exception:
                user_mention = _esc(getattr(user, "first_name", "Unknown"))
            user_username = getattr(user, "username", None)
            user_user = f"@{user_username}" if user_username else "None"
        else:
            sender_chat = getattr(message, "sender_chat", None)
            user_id = getattr(sender_chat, "id", "Unknown")
            user_mention = _esc(getattr(sender_chat, "title", "Anonymous"))
            user_user = "None"

        text = (
            f"<b>{app.mention} {_esc(action)}</b>\n\n"
            f"<b>ᴄʜᴀᴛ ɪᴅ :</b> <code>{_esc(chat_id)}</code>\n"
            f"<b>ᴄʜᴀᴛ ɴᴀᴍᴇ :</b> {chat_title}\n"
            f"<b>ᴄʜᴀᴛ ᴜsᴇʀɴᴀᴍᴇ :</b> {_esc(chat_user)}\n\n"
            f"<b>ᴜsᴇʀ ɪᴅ :</b> <code>{_esc(user_id)}</code>\n"
            f"<b>ɴᴀᴍᴇ :</b> {user_mention}\n"
            f"<b>ᴜsᴇʀɴᴀᴍᴇ :</b> {_esc(user_user)}\n\n"
            f"<b>ᴅᴇᴛᴀɪʟ :</b> {_esc(detail)}"
        )

        if chat_id != LOGGER_ID:
            await _send_log(text)
    except Exception as e:  # noqa: BLE001
        LOGGER(__name__).warning(f"[action_logs] failed: {e}")


async def error_logs(where: str, error: Exception, extra: str = ""):
    """Log an unexpected exception to the log channel + local logger."""
    try:
        LOGGER(__name__).error(
            f"[{where}] {type(error).__name__}: {error}\n{traceback.format_exc()}"
        )
    except Exception:
        pass
    try:
        if not await is_on_off(2):
            return
        tb = traceback.format_exc()
        text = (
            f"<b>⚠️ ᴇʀʀᴏʀ ʟᴏɢ</b>\n\n"
            f"<b>ᴡʜᴇʀᴇ :</b> {_esc(where)}\n"
            f"<b>ᴛʏᴘᴇ :</b> {_esc(type(error).__name__)}\n"
            f"<b>ᴍsɢ :</b> {_esc(str(error))[:800]}\n"
        )
        if extra:
            text += f"<b>ᴇxᴛʀᴀ :</b> {_esc(extra)[:400]}\n"
        text += f"\n<pre>{_esc(tb)[-1500:]}</pre>"
        await _send_log(text)
    except Exception:
        pass
