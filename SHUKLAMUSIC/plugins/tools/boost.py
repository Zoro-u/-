# -----------------------------------------------
# 🔸 StrangerMusic Project
# 🔹 Developed & Maintained by: Shashank Shukla (https://github.com/itzshukla)
# 📅 Copyright © 2025 – All Rights Reserved
#
# 📖 License:
# This source code is open for educational and non-commercial use ONLY.
# You are required to retain this credit in all copies or substantial portions of this file.
# Commercial use, redistribution, or removal of this notice is strictly prohibited
# without prior written permission from the author.
#
# ❤️ Made with dedication and love by ItzShukla
# -----------------------------------------------

from pyrogram import filters, Client
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from SHUKLAMUSIC import app
import config
from SHUKLAMUSIC.utils.branding import BRAND_LINK, BRAND_NAME

@app.on_message(filters.command("boost") & filters.private & filters.user(config.OWNER_ID))
async def show_config(client: Client, message: Message):
    await message.reply_photo(
        photo=config.START_IMG_URL,
        caption=f"<b>✅ {BRAND_NAME} Owner Status</b>\n\n<b>Owner ID:</b> <code>{config.OWNER_ID}</code>\n<b>Logger ID:</b> <code>{config.LOGGER_ID}</code>",
        reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "ᴏᴡɴᴇʀ", url=BRAND_LINK
                    )
                ]
            ]
        ),
    )