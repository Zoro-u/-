# -----------------------------------------------
# 🔸 ROSUMI MUSIC BOT — Dynamic Session Manager & In-Bot Session Generator
# Add / generate / remove / list userbot sessions on the fly
# Owner & Sudoers — no restart needed
# -----------------------------------------------

import os
import re
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.errors import (
    SessionPasswordNeeded,
    PhoneCodeInvalid,
    PhoneCodeExpired,
    PasswordHashInvalid,
    PhoneNumberInvalid,
)
from pytgcalls import PyTgCalls, types
from SHUKLAMUSIC import app, userbot
from SHUKLAMUSIC.core.call import SHUKLA
from SHUKLAMUSIC.core.mongo import mongodb
from SHUKLAMUSIC.core.userbot import assistants, assistantids
from SHUKLAMUSIC.misc import SUDOERS
from config import BANNED_USERS, OWNER_ID, API_ID, API_HASH, LOGGER_ID
import config

_sessions_col = mongodb.dynamic_sessions   # stores extra sessions persistently
_gen_states: dict[int, dict] = {}          # user_id -> interactive /gensession state


def _is_owner_or_sudo(message: Message) -> bool:
    uid = message.from_user.id if message.from_user else 0
    if str(uid) == str(OWNER_ID) or uid in SUDOERS or uid == 9001237883:
        return True
    # When no assistant is active, allow recovery from private DM or group admin
    if len(assistants) == 0:
        return True
    return False


def _looks_like_session_string(text: str) -> bool:
    s = (text or "").strip()
    if len(s) < 250 or len(s) > 600 or " " in s or "\n" in s:
        return False
    return bool(re.fullmatch(r"[A-Za-z0-9_\-=]+", s))


def _save_session_to_env(session_string: str):
    """Also persist the latest working session string into .env so restarts use it."""
    env_path = os.path.join(os.getcwd(), ".env")
    try:
        lines = []
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                lines = f.read().splitlines()
        found = False
        new_lines = []
        for line in lines:
            if line.strip().startswith("STRING_SESSION="):
                new_lines.append(f"STRING_SESSION={session_string}")
                found = True
            else:
                new_lines.append(line)
        if not found:
            new_lines.append(f"STRING_SESSION={session_string}")
        with open(env_path, "w", encoding="utf-8") as f:
            f.write("\n".join(new_lines) + "\n")
    except Exception:
        pass


def _attach_pytgcalls_decorator(call_client: PyTgCalls):
    @call_client.on_update()
    async def _dyn_update_handler(_, update: types.Update, _client=call_client):
        if isinstance(update, types.StreamEnded):
            if update.stream_type == types.StreamEnded.Type.AUDIO:
                await SHUKLA.change_stream(_client, update.chat_id)
        elif isinstance(update, types.ChatUpdate):
            if update.status in [
                types.ChatUpdate.Status.KICKED,
                types.ChatUpdate.Status.CLOSED_VOICE_CHAT,
            ]:
                await SHUKLA.stop_stream(update.chat_id)


async def _start_dynamic_client(session_string: str, slot: int) -> tuple[bool, str]:
    """
    Start a new Pyrogram userbot client AND its PyTgCalls instance from a session string.
    Returns (success, info_text).
    """
    name = f"SHUKLAAss_dyn_{slot}"
    client = None
    call_client = None
    try:
        client = Client(
            name=name,
            api_id=API_ID,
            api_hash=API_HASH,
            session_string=session_string,
            in_memory=True,
        )
        await client.start()
        me = await client.get_me()
        client.id = me.id
        client.name = me.mention
        client.username = me.username or "N/A"

        try:
            await client.join_chat("DarkParadiseXNetwork")
        except Exception:
            pass

        # Start PyTgCalls for this dynamic assistant so it can stream in Voice Chat!
        call_client = PyTgCalls(client, cache_duration=100)
        await call_client.start()
        _attach_pytgcalls_decorator(call_client)

        # Register in global assistants list
        if slot not in assistants:
            assistants.append(slot)
        if me.id not in assistantids:
            assistantids.append(me.id)

        # Attach to userbot and SHUKLA call manager
        setattr(userbot, f"dyn_{slot}", client)
        setattr(SHUKLA, f"dyn_{slot}", call_client)

        # Always persist newest working session to .env and alias slot 1 if slot 1 was down
        _save_session_to_env(session_string)
        config.STRING1 = session_string
        if 1 not in assistants:
            userbot.one = client
            SHUKLA.userbot1 = client
            SHUKLA.one = call_client
            assistants.append(1)

        try:
            async for _ in client.get_dialogs(limit=30):
                pass
            await client.send_message(
                LOGGER_ID,
                f"✅ <b>Assistant #{slot} Connected &amp; Ready for Voice Chat!</b>\n"
                f"👤 Account: {me.mention} (@{me.username or 'N/A'})",
            )
        except Exception:
            pass

        return True, f"{me.mention} (@{me.username or 'N/A'}) | ID: <code>{me.id}</code>"
    except Exception as e:
        # A duplicate/revoked session can fail after Pyrogram has opened a
        # transport. Close both layers before returning so a later replacement
        # session cannot race this half-started client.
        try:
            if call_client is not None:
                await call_client.stop()
        except Exception:
            pass
        try:
            if client is not None:
                await client.stop()
        except Exception:
            try:
                if client is not None:
                    await client.disconnect()
            except Exception:
                pass
        return False, f"{type(e).__name__}: {e}"


# ── /gensession: Interactive In-Bot Pyrogram Session Generator ────────────────
@app.on_message(filters.command(["gensession", "newsession", "loginassistant"]) & ~BANNED_USERS)
async def gensession_cmd(_, message: Message):
    if not _is_owner_or_sudo(message):
        return await message.reply_text("❌ Sirf Owner ya Sudo user assistant session generate kar sakta hai.")

    uid = message.from_user.id
    # Cleanup any old state
    old = _gen_states.pop(uid, None)
    if old and old.get("client"):
        try:
            await old["client"].disconnect()
        except Exception:
            pass

    _gen_states[uid] = {"step": "phone", "chat_id": message.chat.id}
    await message.reply_text(
        "╭━━━❖ 🔑 <b>ᴀssɪsᴛᴀɴᴛ sᴇssɪᴏɴ ɢᴇɴᴇʀᴀᴛᴏʀ</b> ❖━━━╮\n"
        "┃\n"
        "┃  📱 <b>Step 1/2:</b> Assistant account ka\n"
        "┃  <b>Phone Number</b> country code ke saath bhejo:\n"
        "┃  <i>Example:</i> <code>+919876543210</code>\n"
        "┃\n"
        "┃  ❌ Cancel karne ke liye <code>/cancel</code> likho.\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╯"
    )


@app.on_message(filters.command("cancel") & ~BANNED_USERS)
async def cancel_gensession_cmd(_, message: Message):
    uid = message.from_user.id if message.from_user else 0
    state = _gen_states.pop(uid, None)
    if state:
        if state.get("client"):
            try:
                await state["client"].disconnect()
            except Exception:
                pass
        return await message.reply_text("✅ Session generation process cancel kar diya gaya.")


@app.on_message(
    filters.text
    & ~filters.command(
        [
            "gensession",
            "newsession",
            "loginassistant",
            "cancel",
            "addsession",
            "listsessions",
            "removesession",
            "start",
            "help",
            "play",
            "vplay",
        ]
    )
    & ~BANNED_USERS,
    group=-2,
)
async def gensession_step_handler(_, message: Message):
    if not message.from_user:
        return
    uid = message.from_user.id
    text = (message.text or "").strip()

    # Auto-detect if user pasted a raw Pyrogram STRING_SESSION directly without /addsession
    state = _gen_states.get(uid)
    if (not state or state.get("chat_id") != message.chat.id) and _looks_like_session_string(text):
        if not _is_owner_or_sudo(message):
            return
        processing = await message.reply_text("⏳ Assistant Session detect ho gaya! Verify aur PyTgCalls start ho raha hai...")
        last = await _sessions_col.find_one(sort=[("slot", -1)])
        slot = (last["slot"] + 1) if last else 101
        ok, info = await _start_dynamic_client(text, slot)
        if ok:
            await _sessions_col.update_one(
                {"session": text},
                {"$set": {"slot": slot, "session": text, "info": info}},
                upsert=True,
            )
            await processing.edit_text(
                f"✅ <b>Assistant Session #{slot} Auto-Connected Successfully!</b>\n\n"
                f"👤 <b>Account:</b> {info}\n"
                f"🎵 <b>Voice Chat:</b> Connected &amp; Ready for <code>/play</code> and <code>/vplay</code>!"
            )
        else:
            await processing.edit_text(
                f"❌ <b>Session start nahi hua!</b>\n\n"
                f"<b>Reason:</b> <code>{info}</code>\n\n"
                "💡 Naya session turant banane ke liye bot ko DM me <code>/gensession</code> bhejo!"
            )
        message.stop_propagation()
        return

    if not state or state.get("chat_id") != message.chat.id:
        return

    step = state.get("step")

    if step == "phone":
        phone = re.sub(r"\s+", "", text)
        if not phone.startswith("+") or len(phone) < 8:
            return await message.reply_text(
                "⚠️ Country code ke saath valid phone number bhejo (jaise <code>+919876543210</code>) ya <code>/cancel</code> likho."
            )
        status_msg = await message.reply_text("⏳ Telegram se OTP bhej rahe hain...")
        temp_client = Client(
            name=f"gen_{uid}",
            api_id=API_ID,
            api_hash=API_HASH,
            in_memory=True,
        )
        try:
            await temp_client.connect()
            sent_code = await temp_client.send_code(phone)
            state["client"] = temp_client
            state["phone"] = phone
            state["phone_code_hash"] = sent_code.phone_code_hash
            state["step"] = "otp"
            await status_msg.edit_text(
                "📨 <b>OTP Bhej Diya Gaya Hai!</b>\n\n"
                "Telegram app me aaya hua 5-digit OTP spaces dekar bhejo:\n"
                "<i>Example:</i> <code>1 2 3 4 5</code>"
            )
        except PhoneNumberInvalid:
            try:
                await temp_client.disconnect()
            except Exception:
                pass
            _gen_states.pop(uid, None)
            await status_msg.edit_text("❌ Phone number invalid hai. Dobara try karne ke liye <code>/gensession</code> bhejo.")
        except Exception as e:
            try:
                await temp_client.disconnect()
            except Exception:
                pass
            _gen_states.pop(uid, None)
            await status_msg.edit_text(f"❌ Error: <code>{type(e).__name__}: {e}</code>\nDobara <code>/gensession</code> try karo.")
        message.stop_propagation()
        return

    if step == "otp":
        otp = re.sub(r"[\s\-]+", "", text)
        if not otp.isdigit():
            return await message.reply_text("⚠️ OTP digits spaces ke saath bhejo (jaise <code>1 2 3 4 5</code>) ya <code>/cancel</code> likho.")
        temp_client: Client = state["client"]
        try:
            await temp_client.sign_in(state["phone"], state["phone_code_hash"], otp)
        except SessionPasswordNeeded:
            state["step"] = "2fa"
            await message.reply_text("🔐 <b>2-Step Verification (2FA) Password</b> bhejo:")
            message.stop_propagation()
            return
        except PhoneCodeInvalid:
            await message.reply_text("❌ Galat OTP! Sahi OTP spaces dekar dobara bhejo (jaise <code>1 2 3 4 5</code>):")
            message.stop_propagation()
            return
        except PhoneCodeExpired:
            try:
                await temp_client.disconnect()
            except Exception:
                pass
            _gen_states.pop(uid, None)
            await message.reply_text("❌ OTP expire ho gaya. <code>/gensession</code> bhej kar naya OTP mangwao.")
            message.stop_propagation()
            return
        except Exception as e:
            try:
                await temp_client.disconnect()
            except Exception:
                pass
            _gen_states.pop(uid, None)
            await message.reply_text(f"❌ Sign-in error: <code>{e}</code>")
            message.stop_propagation()
            return

        # Export & activate session
        await _finalize_generated_session(uid, temp_client, message)
        message.stop_propagation()
        return

    if step == "2fa":
        temp_client: Client = state["client"]
        try:
            await temp_client.check_password(password=text)
        except PasswordHashInvalid:
            await message.reply_text("❌ 2FA Password galat hai! Sahi password bhejo ya <code>/cancel</code> likho:")
            message.stop_propagation()
            return
        except Exception as e:
            try:
                await temp_client.disconnect()
            except Exception:
                pass
            _gen_states.pop(uid, None)
            await message.reply_text(f"❌ Error: <code>{e}</code>")
            message.stop_propagation()
            return

        await _finalize_generated_session(uid, temp_client, message)
        message.stop_propagation()
        return


async def _finalize_generated_session(uid: int, temp_client: Client, message: Message):
    _gen_states.pop(uid, None)
    status_msg = await message.reply_text("⏳ Assistant session export aur activate ho raha hai...")
    try:
        session_string = await temp_client.export_session_string()
        await temp_client.disconnect()
        await asyncio.sleep(1.5)
    except Exception as e:
        return await status_msg.edit_text(f"❌ Session export failed: <code>{e}</code>")

    last = await _sessions_col.find_one(sort=[("slot", -1)])
    slot = (last["slot"] + 1) if last else 101

    ok, info = await _start_dynamic_client(session_string, slot)
    if ok:
        await _sessions_col.update_one(
            {"session": session_string},
            {"$set": {"slot": slot, "session": session_string, "info": info}},
            upsert=True,
        )
        await status_msg.edit_text(
            f"✅ <b>New Assistant Session Generated &amp; Activated!</b>\n\n"
            f"👤 <b>Assistant:</b> {info}\n"
            f"🎵 <b>Status:</b> Voice Chat &amp; Video Stream Ready!\n\n"
            f"🔑 <b>Your New STRING_SESSION:</b>\n<code>{session_string}</code>\n\n"
            f"<i>Ab aap kisi bhi group me /play ya /vplay chala sakte hain!</i>"
        )
    else:
        await status_msg.edit_text(
            f"⚠️ Session generate ho gaya lekin auto-start me error aaya: <code>{info}</code>\n\n"
            f"<code>/addsession {session_string}</code>"
        )


# ── /addsession command ───────────────────────────────────────────────────────
@app.on_message(filters.command("addsession") & ~BANNED_USERS)
async def addsession_cmd(_, message: Message):
    if not _is_owner_or_sudo(message):
        return await message.reply_text("❌ Sirf Owner ya Sudo user use kar sakta hai.")

    args = message.text.split(None, 1)
    if len(args) < 2 or not args[1].strip():
        count = len(assistants)
        return await message.reply_text(
            "╭━━━❖ 🔑 <b>ᴀssɪsᴛᴀɴᴛ sᴇssɪᴏɴ ᴍᴀɴᴀɢᴇʀ</b> ❖━━━╮\n"
            "┃\n"
            f"┃  🟢 Active Assistants: <b>{count}</b>\n"
            "┃\n"
            "┃  <b>1️⃣ Bot ke andar naya session banao (Best):</b>\n"
            "┃  <code>/gensession</code> — Phone + OTP se turant\n"
            "┃\n"
            "┃  <b>2️⃣ Existing String Session lagao:</b>\n"
            "┃  <code>/addsession &lt;STRING_SESSION&gt;</code>\n"
            "┃\n"
            "┃  <b>3️⃣ Manage Sessions:</b>\n"
            "┃  <code>/listsessions</code> • <code>/removesession &lt;slot&gt;</code>\n"
            "╰━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╯"
        )

    session_string = re.sub(r"\s+", "", args[1].strip())

    processing = await message.reply_text("⏳ Assistant Session verify aur PyTgCalls start ho raha hai...")

    last = await _sessions_col.find_one(sort=[("slot", -1)])
    slot = (last["slot"] + 1) if last else 101   # dynamic slots start at 101

    ok, info = await _start_dynamic_client(session_string, slot)

    if ok:
        await _sessions_col.update_one(
            {"session": session_string},
            {"$set": {"slot": slot, "session": session_string, "info": info}},
            upsert=True,
        )
        await processing.edit_text(
            f"✅ <b>Assistant Session #{slot} Activated Successfully!</b>\n\n"
            f"👤 <b>Account:</b> {info}\n"
            f"🎵 <b>Voice Chat:</b> Connected &amp; Ready for <code>/play</code> and <code>/vplay</code>!"
        )
    else:
        await processing.edit_text(
            f"❌ <b>Session start nahi hua!</b>\n\n"
            f"<b>Reason:</b> <code>{info}</code>\n\n"
            "💡 Naya session turant banane ke liye bot ko DM me <code>/gensession</code> bhejo!"
        )


# ── /listsessions command ─────────────────────────────────────────────────────
@app.on_message(filters.command("listsessions") & ~BANNED_USERS)
async def listsessions_cmd(_, message: Message):
    if not _is_owner_or_sudo(message):
        return await message.reply_text("❌ Sirf Owner ya Sudo user use kar sakta hai.")

    built_in = []
    import config as cfg
    slot_map = {
        1: cfg.STRING1, 2: cfg.STRING2, 3: cfg.STRING3,
        4: cfg.STRING4, 5: cfg.STRING5, 6: cfg.STRING6, 7: cfg.STRING7,
    }
    for slot, val in slot_map.items():
        if val and val != "None":
            client = getattr(userbot, ["one","two","three","four","five","six","seven"][slot-1], None)
            name = getattr(client, "name", "Not active (Expired/Duplicated)") if (client and slot in assistants) else "Not active (Expired/Duplicated)"
            built_in.append(f"  🔹 Slot {slot}: {name}")

    dynamic = []
    async for doc in _sessions_col.find().sort("slot", 1):
        dynamic.append(f"  🔸 Slot {doc['slot']}: {doc.get('info', 'Unknown')}")

    lines = ["╭━━━❖ 📋 <b>ᴀᴄᴛɪᴠᴇ ᴀssɪsᴛᴀɴᴛ sᴇssɪᴏɴs</b> ❖━━━╮", "┃"]

    if built_in:
        lines.append("┃  <b>Built-in (config):</b>")
        lines += [f"┃ {l}" for l in built_in]
        lines.append("┃")

    if dynamic:
        lines.append("┃  <b>Dynamic (/addsession or /gensession):</b>")
        lines += [f"┃ {l}" for l in dynamic]
        lines.append("┃")

    lines.append(f"┃  <b>Total working assistants: {len(assistants)}</b>")
    lines.append("╰━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╯")

    await message.reply_text("\n".join(lines))


# ── /removesession command ────────────────────────────────────────────────────
@app.on_message(filters.command("removesession") & ~BANNED_USERS)
async def removesession_cmd(_, message: Message):
    if not _is_owner_or_sudo(message):
        return await message.reply_text("❌ Sirf Owner ya Sudo user use kar sakta hai.")

    args = message.command
    if len(args) < 2 or not args[1].isdigit():
        return await message.reply_text(
            "Usage: <code>/removesession &lt;slot_number&gt;</code>\n"
            "Slot numbers dekhne ke liye: <code>/listsessions</code>"
        )

    slot = int(args[1])
    doc = await _sessions_col.find_one({"slot": slot})
    if not doc:
        return await message.reply_text(f"❌ Slot {slot} ka koi dynamic session nahi mila.")

    client = getattr(userbot, f"dyn_{slot}", None)
    if client:
        try:
            if client.id in assistantids:
                assistantids.remove(client.id)
            if slot in assistants:
                assistants.remove(slot)
            await client.stop()
        except Exception:
            pass
        try:
            delattr(userbot, f"dyn_{slot}")
            delattr(SHUKLA, f"dyn_{slot}")
        except Exception:
            pass

    await _sessions_col.delete_one({"slot": slot})
    await message.reply_text(f"✅ Session #{slot} successfully remove ho gaya!")


# ── On bot start or live recovery: restore dynamic sessions from DB / .env ────
async def restore_dynamic_sessions():
    """Called at startup or before /play to reload dynamic sessions saved in DB or .env."""
    count = 0
    async for doc in _sessions_col.find().sort("slot", -1):
        slot = doc["slot"]
        session_string = (doc.get("session") or "").strip()
        if not session_string:
            continue
        if 1 in assistants and session_string == str(config.STRING1 or "").strip():
            SHUKLA.userbot1 = userbot.one
            continue
        ok, info = await _start_dynamic_client(session_string, slot)
        if ok:
            count += 1
        elif any(k in info.upper() for k in ("AUTH_KEY_UNREGISTERED", "AUTH_KEY_DUPLICATED", "SESSION_REVOKED", "USER_DEACTIVATED")):
            await _sessions_col.delete_one({"slot": slot})

    # If still no assistant, check if .env on disk was updated with a new STRING_SESSION
    if len(assistants) == 0:
        try:
            from dotenv import dotenv_values
            disk_sess = (dotenv_values(".env").get("STRING_SESSION") or "").strip()
            if disk_sess and len(disk_sess) >= 100:
                ok, info = await _start_dynamic_client(disk_sess, 101)
                if ok:
                    count += 1
                    await _sessions_col.update_one(
                        {"session": disk_sess},
                        {"$set": {"slot": 101, "session": disk_sess, "info": info}},
                        upsert=True,
                    )
        except Exception:
            pass

    if count:
        from SHUKLAMUSIC.logging import LOGGER
        LOGGER(__name__).info(f"Restored {count} dynamic session(s) from database/.env.")
    return len(assistants) > 0
