"""Guarantee that every private message gets *some* reply.

If a plugin handler crashes, hangs on a slow network call, or never loads, the
user sees total silence and cannot tell whether the bot is offline. This module
tracks which chats the bot already answered and sends a short fallback message
when nothing was sent in time.
"""

import asyncio
import time

# chat_id -> monotonic timestamp of the last outgoing message
_LAST_REPLY = {}

# How long to wait for a real handler to answer before the fallback fires.
FALLBACK_DELAY = 12.0

FALLBACK_TEXT = (
    "✅ <b>Bot online hai</b>\n\n"
    "Aapka message mil gaya, lekin us command ka handler jawab nahi de paaya. "
    "Thodi der baad dobara try karo ya /start bhejo.\n\n"
    "<i>Agar ye message baar-baar aaye to console log check karo.</i>"
)


def mark_replied(chat_id) -> None:
    """Record that the bot answered in ``chat_id``."""
    try:
        _LAST_REPLY[int(chat_id)] = time.monotonic()
    except (TypeError, ValueError):
        pass


def replied_since(chat_id, since: float) -> bool:
    try:
        return _LAST_REPLY.get(int(chat_id), 0.0) >= since
    except (TypeError, ValueError):
        return False


async def ensure_reply(client, message, delay: float = FALLBACK_DELAY):
    """Send a fallback reply if ``message`` was not answered within ``delay``."""
    started = time.monotonic()
    chat_id = getattr(getattr(message, "chat", None), "id", None)
    if chat_id is None:
        return
    await asyncio.sleep(delay)
    if replied_since(chat_id, started):
        return
    try:
        await client.send_message(chat_id, FALLBACK_TEXT)
        mark_replied(chat_id)
    except Exception:
        pass


def install(client) -> None:
    """Register the private-chat watchdog on ``client``.

    Only commands are watched: a plain "hi" may legitimately be ignored, but a
    command that gets no answer looks exactly like a dead bot.
    """
    from pyrogram import filters

    @client.on_message(filters.private & filters.text, group=1000)
    async def _private_watchdog(_client, message):
        text = (message.text or "").strip()
        if not text.startswith("/"):
            return
        try:
            from SHUKLAMUSIC.utils.tasks import spawn

            spawn(ensure_reply(_client, message), name="reply-watchdog")
        except Exception:
            asyncio.create_task(ensure_reply(_client, message))
