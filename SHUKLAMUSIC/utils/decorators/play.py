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
from pyrogram.enums import ChatMemberStatus
from pyrogram.errors import (
    ChatAdminRequired,
    InviteRequestSent,
    PeerIdInvalid,
    UserAlreadyParticipant,
    UserNotParticipant,
)
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from SHUKLAMUSIC import YouTube, app
from SHUKLAMUSIC.misc import SUDOERS
from SHUKLAMUSIC.utils.database import (
    get_assistant,
    get_cmode,
    get_lang,
    get_playmode,
    get_playtype,
    is_active_chat,
    is_maintenance,
)
from SHUKLAMUSIC.utils.inline import botplaylist_markup
from config import PLAYLIST_IMG_URL, SUPPORT_CHAT, adminlist
from strings import get_string

links = {}


def PlayWrapper(command):
    async def wrapper(client, message):
        language = await get_lang(message.chat.id)
        _ = get_string(language)
        if message.sender_chat:
            from pyrogram.enums import ButtonStyle as _BS
            upl = InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton(
                            text="🔧 ʜᴏᴡ ᴛᴏ ғɪx ?",
                            callback_data="SHUKLAmousAdmin",
                            style=_BS.DANGER,
                        ),
                    ],
                    [
                        InlineKeyboardButton(
                            text="💬 sᴜᴘᴘᴏʀᴛ",
                            url=config.SUPPORT_CHAT,
                            style=_BS.PRIMARY,
                        ),
                    ],
                ]
            )
            return await message.reply_text(_["general_3"], reply_markup=upl)

        if await is_maintenance() is False:
            if message.from_user.id not in SUDOERS:
                return await message.reply_text(
                    text=f"{app.mention} ɪs ᴜɴᴅᴇʀ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ, ᴠɪsɪᴛ <a href={SUPPORT_CHAT}>sᴜᴘᴘᴏʀᴛ ᴄʜᴀᴛ</a> ғᴏʀ ᴋɴᴏᴡɪɴɢ ᴛʜᴇ ʀᴇᴀsᴏɴ.",
                    disable_web_page_preview=True,
                )

        try:
            await message.delete()
        except:
            pass

        audio_telegram = (
            (message.reply_to_message.audio or message.reply_to_message.voice)
            if message.reply_to_message
            else None
        )
        video_telegram = (
            (message.reply_to_message.video or message.reply_to_message.document)
            if message.reply_to_message
            else None
        )
        url = await YouTube.url(message)
        if audio_telegram is None and video_telegram is None and url is None:
            if len(message.command) < 2:
                if "stream" in message.command:
                    return await message.reply_text(_["str_1"])
                buttons = botplaylist_markup(_)
                return await message.reply_photo(
                    photo=PLAYLIST_IMG_URL,
                    caption=_["play_18"],
                    reply_markup=InlineKeyboardMarkup(buttons),
                )
        if message.command[0][0] == "c":
            chat_id = await get_cmode(message.chat.id)
            if chat_id is None:
                return await message.reply_text(_["setting_7"])
            try:
                chat = await app.get_chat(chat_id)
            except:
                return await message.reply_text(_["cplay_4"])
            channel = chat.title
        else:
            chat_id = message.chat.id
            channel = None
        playmode = await get_playmode(message.chat.id)
        playty = await get_playtype(message.chat.id)
        if playty != "Everyone":
            if message.from_user.id not in SUDOERS:
                admins = adminlist.get(message.chat.id)
                if not admins:
                    return await message.reply_text(_["admin_13"])
                else:
                    if message.from_user.id not in admins:
                        return await message.reply_text(_["play_4"])
        if message.command[0][0] == "v":
            video = True
        else:
            if "-v" in message.text:
                video = True
            else:
                video = True if message.command[0][1] == "v" else None
        if message.command[0][-1] == "e":
            if not await is_active_chat(chat_id):
                return await message.reply_text(_["play_16"])
            fplay = True
        else:
            fplay = None

        if not await is_active_chat(chat_id):
            from SHUKLAMUSIC.core.userbot import assistant_ready, assistants
            from SHUKLAMUSIC.core.call import call_ready
            if not assistants and not assistant_ready.is_set():
                try:
                    await asyncio.wait_for(assistant_ready.wait(), timeout=15)
                except asyncio.TimeoutError:
                    pass
            if assistants and not call_ready.is_set():
                try:
                    await asyncio.wait_for(call_ready.wait(), timeout=15)
                except asyncio.TimeoutError:
                    pass
            userbot = await get_assistant(chat_id)
            if not userbot:
                try:
                    from SHUKLAMUSIC.plugins.sudo.addsession import restore_dynamic_sessions
                    if await restore_dynamic_sessions():
                        userbot = await get_assistant(chat_id)
                except Exception:
                    pass
            if not userbot:
                return await message.reply_text(
                    "⚠️ <b>ᴀssɪsᴛᴀɴᴛ sᴇssɪᴏɴ ᴇxᴘɪʀᴇᴅ / ᴅᴜᴘʟɪᴄᴀᴛᴇᴅ!</b>\n\n"
                    "Telegram server ne purana <code>STRING_SESSION</code> invalidate kar diya hai (<code>406 AUTH_KEY_DUPLICATED</code> — jab same session 2 servers pe ek saath chalta hai).\n\n"
                    "✅ <b>10 Second Fix (Bina Restart Kiye):</b>\n"
                    "• Bot ko DM ya Group me seedha apna naya <code>STRING_SESSION</code> paste kar do, <b>YA</b>\n"
                    "• Bot ko DM me <code>/gensession</code> bhejo (Phone + OTP se turant naya Assistant connect ho jayega), <b>YA</b>\n"
                    "• Web Dashboard ke <b>Bot Console</b> me naya <code>STRING_SESSION</code> save karo!"
                )
            need_join = False
            try:
                try:
                    get = await app.get_chat_member(chat_id, userbot.id)
                except ChatAdminRequired:
                    return await message.reply_text(_["call_1"])
                if (
                    get.status == ChatMemberStatus.BANNED
                    or get.status == ChatMemberStatus.RESTRICTED
                ):
                    try:
                        await app.unban_chat_member(chat_id, userbot.id)
                        need_join = True
                    except Exception:
                        return await message.reply_text(
                            _["call_2"].format(
                                app.mention, userbot.id, userbot.name, userbot.username
                            ),
                            reply_markup=InlineKeyboardMarkup(
                                [[InlineKeyboardButton(text="๏ 𝗨ɴʙᴀɴ 𝗔ssɪsᴛᴀɴᴛ ๏", callback_data="unban_assistant")]]
                            ),
                        )
                elif get.status == ChatMemberStatus.LEFT:
                    need_join = True
            except (UserNotParticipant, PeerIdInvalid):
                need_join = True

            if need_join:
                myu = await message.reply_text(_["call_4"].format(app.mention))
                joined = False

                # ── 1. Try direct add_chat_members first (works for channels and groups when allowed) ──
                try:
                    await app.add_chat_members(chat_id, userbot.id)
                    joined = True
                except UserAlreadyParticipant:
                    joined = True
                except Exception:
                    pass

                # ── 2. Join via invite link ──
                if not joined:
                    invitelink = links.get(chat_id)
                    if not invitelink:
                        if message.chat.username and message.command[0][0] != "c":
                            invitelink = message.chat.username
                        else:
                            try:
                                invitelink = await app.export_chat_invite_link(chat_id)
                            except ChatAdminRequired:
                                await myu.delete()
                                return await message.reply_text(_["call_1"])
                            except Exception as e:
                                await myu.delete()
                                return await message.reply_text(
                                    _["call_3"].format(app.mention, type(e).__name__)
                                )

                    candidate_links = [invitelink]
                    if invitelink.startswith("https://t.me/+"):
                        candidate_links.append(
                            invitelink.replace("https://t.me/+", "https://t.me/joinchat/")
                        )
                    elif invitelink.startswith("https://t.me/joinchat/"):
                        candidate_links.append(
                            invitelink.replace("https://t.me/joinchat/", "https://t.me/+")
                        )

                    last_err = None
                    for cand in candidate_links:
                        try:
                            await asyncio.sleep(0.5)
                            await userbot.join_chat(cand)
                            joined = True
                            links[chat_id] = cand
                            break
                        except InviteRequestSent:
                            try:
                                await app.approve_chat_join_request(chat_id, userbot.id)
                                await asyncio.sleep(1)
                                await myu.edit(_["call_5"].format(app.mention))
                                joined = True
                                links[chat_id] = cand
                                break
                            except Exception as e:
                                last_err = e
                        except UserAlreadyParticipant:
                            joined = True
                            links[chat_id] = cand
                            break
                        except Exception as e:
                            last_err = e

                    if not joined and last_err is not None:
                        # Refresh expired invite link once if cached link failed
                        try:
                            fresh_link = await app.export_chat_invite_link(chat_id)
                            await userbot.join_chat(fresh_link)
                            joined = True
                            links[chat_id] = fresh_link
                        except UserAlreadyParticipant:
                            joined = True
                        except InviteRequestSent:
                            try:
                                await app.approve_chat_join_request(chat_id, userbot.id)
                                joined = True
                            except Exception as e2:
                                await myu.delete()
                                return await message.reply_text(
                                    _["call_3"].format(app.mention, type(e2).__name__)
                                )
                        except Exception as e2:
                            await myu.delete()
                            return await message.reply_text(
                                _["call_3"].format(app.mention, type(e2).__name__)
                            )

                try:
                    await myu.delete()
                except Exception:
                    pass

            # Ensure assistant has the chat peer cached for PyTgCalls
            try:
                await userbot.resolve_peer(chat_id)
            except Exception:
                try:
                    await userbot.get_chat(chat_id)
                except Exception:
                    pass

        return await command(
            client,
            message,
            _,
            chat_id,
            video,
            channel,
            playmode,
            url,
            fplay,
        )

    return wrapper
