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
from pyrogram.enums import ParseMode
from SHUKLAMUSIC import app, userbot
from SHUKLAMUSIC.utils.database import is_on_off
from config import LOGGER_ID


async def play_logs(message, streamtype):
    if not await is_on_off(2) or not LOGGER_ID:
        return
    raw_text = (message.text or message.caption or "").strip()
    parts = raw_text.split(None, 1)
    query = parts[1] if len(parts) > 1 else "Telegram Media / Direct Stream"
    chat_title = getattr(message.chat, "title", None) or "Private / Channel"
    chat_uname = f"@{message.chat.username}" if getattr(message.chat, "username", None) else "Private Group"
    user_id = message.from_user.id if message.from_user else 0
    user_mention = message.from_user.mention if message.from_user else "Anonymous Admin"
    user_uname = f"@{message.from_user.username}" if (message.from_user and message.from_user.username) else "No Username"

    logger_text = (
        f"<b><u>🎵 {app.mention} ᴘʟᴀʏ ʟᴏɢ</u></b>\n\n"
        f"<b>📌 ᴄʜᴀᴛ ɪᴅ :</b> <code>{message.chat.id}</code>\n"
        f"<b>🏷️ ᴄʜᴀᴛ ɴᴀᴍᴇ :</b> {chat_title}\n"
        f"<b>🔗 ᴄʜᴀᴛ ᴜsᴇʀɴᴀᴍᴇ :</b> {chat_uname}\n\n"
        f"<b>👤 ᴜsᴇʀ ɪᴅ :</b> <code>{user_id}</code>\n"
        f"<b>✨ ɴᴀᴍᴇ :</b> {user_mention}\n"
        f"<b>🌐 ᴜsᴇʀɴᴀᴍᴇ :</b> {user_uname}\n\n"
        f"<b>🎶 ǫᴜᴇʀʏ :</b> <code>{query[:120]}</code>\n"
        f"<b>📺 sᴛʀᴇᴀᴍᴛʏᴘᴇ :</b> <code>{streamtype}</code>"
    )
    if message.chat.id != LOGGER_ID:
        try:
            await app.send_message(
                chat_id=LOGGER_ID,
                text=logger_text,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
        except Exception:
            try:
                if getattr(userbot, "one", None):
                    await userbot.one.send_message(
                        chat_id=LOGGER_ID,
                        text=logger_text,
                        parse_mode=ParseMode.HTML,
                    )
            except Exception:
                pass
    return
