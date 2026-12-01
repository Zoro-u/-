# -----------------------------------------------
# 🔸 Rosumi Music Bot — Central Image Manager
# 🔹 Lets the owner/sudo change the image/video used at EVERY place in the bot
#    with a single command:  /setimg <slot> <url|reply|upload>
# -----------------------------------------------
"""
Every visual slot in the bot is registered here.  A slot maps a short,
user-friendly name (e.g. ``help``) to one or more ``config`` attributes.

``/setimg help <url>`` then simply does ``setattr(config, "HELP_IMG_URL", url)``
and persists it in MongoDB so the choice survives restarts.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

import config
from SHUKLAMUSIC import LOGGER

# ── Slot registry ────────────────────────────────────────────────────────────
#   name -> (list_of_config_attrs, human label, emoji)
IMAGE_SLOTS: Dict[str, Tuple[List[str], str, str]] = {
    # ── core ──
    "start":       (["START_IMG_URL"],                              "Start Menu",            "🏠"),
    "start_pics":  (["START_PICS"],                                 "Start Photo List",      "🖼️"),
    "ping":        (["PING_IMG_URL", "PING_VIDEO_URL"],             "Ping",                  "📡"),
    "stats":       (["STATS_IMG_URL"],                              "Stats",                 "📊"),
    "playlist":    (["PLAYLIST_IMG_URL"],                           "Playlist",              "📃"),
    "stream":      (["STREAM_IMG_URL"],                             "Now Playing",           "🎧"),
    "welcome":     (["WELCOME_BACKGROUND_URL"],                     "Welcome",               "👋"),
    "game":        (["GAME_BACKGROUND_URL"],                        "Games",                 "🎮"),
    # ── panels ──
    "help":        (["HELP_IMG_URL"],                               "Help Panel",            "❓"),
    "about":       (["ABOUT_IMG_URL"],                              "About Panel",           "ℹ️"),
    "sudo":        (["SUDO_IMG_URL"],                               "Sudo Panel",            "🛡️"),
    "chatbot":     (["CHATBOT_IMG_URL"],                            "Chatbot",               "🤖"),
    "download":    (["DOWNLOAD_IMG_URL"],                           "Download",              "⬇️"),
    "queue":       (["QUEUE_IMG_URL"],                              "Queue",                 "📥"),
    "rank":        (["RANK_IMG_URL"],                               "Leaderboard / Rank",    "🏆"),
    # ── tools ──
    "whisper":     (["WHISPER_IMG_URL"],                            "Whisper",               "💌"),
    "chatlog":     (["CHATLOG_IMG_URL"],                            "Chat Log",              "📝"),
    "upi":         (["UPI_IMG_URL"],                                "UPI / Payment",         "💳"),
    "bugs":        (["BUGS_IMG_URL"],                               "Bug Report",            "🐞"),
    "bkc":         (["BKC_IMG_URL"],                                "BKC Tool",              "🎴"),
    "inline":      (["INLINE_IMG_URL"],                             "Inline Results",        "🔎"),
    "nightmode":   (["NIGHTMODE_IMG_URL"],                          "Night Mode",            "🌙"),
    "fight":       (["FIGHT_IMG_URL"],                              "Chat Fight",            "⚔️"),
    "botschk":     (["BOTSCHK_IMG_URL"],                            "Bot Check",             "🔍"),
    # ── sources ──
    "youtube":     (["YOUTUBE_IMG_URL"],                            "YouTube",               "▶️"),
    "soundcloud":  (["SOUNCLOUD_IMG_URL"],                          "SoundCloud",            "☁️"),
    "spotify_artist":   (["SPOTIFY_ARTIST_IMG_URL"],                "Spotify Artist",        "🎤"),
    "spotify_album":    (["SPOTIFY_ALBUM_IMG_URL"],                 "Spotify Album",         "💿"),
    "spotify_playlist": (["SPOTIFY_PLAYLIST_IMG_URL"],              "Spotify Playlist",      "📀"),
    "telegram_audio":   (["TELEGRAM_AUDIO_URL"],                    "Telegram Audio",        "🎵"),
    "telegram_video":   (["TELEGRAM_VIDEO_URL"],                    "Telegram Video",        "🎬"),
    "shashank":    (["SHASHANK_IMG"],                               "Owner / Credits",       "👤"),
}

# Slots that hold a *list* of urls instead of a single one.
LIST_SLOTS = {"start_pics", "shashank"}

# Slots that also drive the rotating /start media list.
START_LIKE_SLOTS = {"start"}

VIDEO_EXT = (".mp4", ".m4v", ".mov", ".mkv", ".webm")

ALL_SLOTS = list(IMAGE_SLOTS.keys())


def is_video(url: str) -> bool:
    return str(url or "").lower().split("?")[0].endswith(VIDEO_EXT)


def slot_label(slot: str) -> str:
    meta = IMAGE_SLOTS.get(slot)
    return meta[1] if meta else slot.title()


def slot_emoji(slot: str) -> str:
    meta = IMAGE_SLOTS.get(slot)
    return meta[2] if meta else "🖼️"


def current_value(slot: str):
    """Return the live value currently used for ``slot``."""
    meta = IMAGE_SLOTS.get(slot)
    if not meta:
        return None
    attrs = meta[0]
    vals = []
    for attr in attrs:
        v = getattr(config, attr, None)
        if isinstance(v, (list, tuple)):
            vals.extend(list(v))
        elif v:
            vals.append(str(v))
    if slot in LIST_SLOTS:
        return list(getattr(config, attrs[0], []) or [])
    return vals[0] if vals else "—"


def apply_slot(slot: str, urls: List[str]) -> bool:
    """
    Apply ``urls`` to every config attribute registered for ``slot``.
    Returns True when the slot was applied.
    """
    meta = IMAGE_SLOTS.get(slot)
    if not meta or not urls:
        return False

    attrs, _label, _emoji = meta
    urls = [u.strip() for u in urls if u and str(u).strip()]
    if not urls:
        return False

    for attr in attrs:
        try:
            if slot in LIST_SLOTS:
                setattr(config, attr, list(urls))
            else:
                setattr(config, attr, urls[0])
        except Exception as exc:  # pragma: no cover - defensive
            LOGGER(__name__).warning(f"[images] could not set {attr}: {exc}")

    # Keep the rotating /start media list in sync when the start slot changes.
    if slot in START_LIKE_SLOTS:
        try:
            config.START_MEDIA = list(urls)
        except Exception:
            pass
        try:
            non_video = [u for u in urls if not is_video(u)]
            if non_video:
                config.START_PICS = non_video
        except Exception:
            pass

    LOGGER(__name__).info(f"[images] slot '{slot}' → {urls[:3]}")
    return True


def apply_all(urls: List[str]) -> int:
    """Apply the same url(s) to every single slot. Returns how many were set."""
    count = 0
    for slot in ALL_SLOTS:
        if apply_slot(slot, urls):
            count += 1
    return count


def reset_slot(slot: str) -> bool:
    """Restore a slot to the value shipped in config.py."""
    defaults = getattr(config, "IMAGE_DEFAULTS", {}) or {}
    if slot not in defaults:
        return False
    val = defaults[slot]
    urls = list(val) if isinstance(val, (list, tuple)) else [str(val)]
    return apply_slot(slot, urls)


def reset_all() -> int:
    count = 0
    for slot in ALL_SLOTS:
        if reset_slot(slot):
            count += 1
    return count


# ── MongoDB persistence ──────────────────────────────────────────────────────
def _col():
    from SHUKLAMUSIC.core.mongo import mongodb
    return mongodb.bot_images


async def save_slot(slot: str, urls: List[str]) -> None:
    try:
        await _col().update_one(
            {"target": slot},
            {"$set": {"target": slot, "urls": list(urls)}},
            upsert=True,
        )
    except Exception as exc:
        LOGGER(__name__).warning(f"[images] save failed for '{slot}': {exc}")


async def delete_slot(slot: str) -> None:
    try:
        await _col().delete_one({"target": slot})
    except Exception as exc:
        LOGGER(__name__).warning(f"[images] delete failed for '{slot}': {exc}")


async def load_saved() -> int:
    """Load every persisted slot back into config on boot."""
    applied = 0
    try:
        async for doc in _col().find({}):
            slot = doc.get("target")
            urls = doc.get("urls") or []
            if slot and urls and apply_slot(slot, urls):
                applied += 1
    except Exception as exc:
        LOGGER(__name__).warning(f"[images] load failed: {exc}")
    if applied:
        LOGGER(__name__).info(f"[images] restored {applied} saved image slot(s)")
    return applied


# ── Pretty rendering ─────────────────────────────────────────────────────────
def _short(url: str, limit: int = 46) -> str:
    url = str(url or "")
    if len(url) <= limit:
        return url
    return url[: limit - 3] + "…"


def render_panel() -> str:
    """Build the /images overview panel."""
    lines = [
        "╭━━━━━━━━━━━━━━━━━━━━━━━━╮",
        "   🖼️ <b>ʀᴏsᴜᴍɪ ɪᴍᴀɢᴇ ᴍᴀɴᴀɢᴇʀ</b>",
        "╰━━━━━━━━━━━━━━━━━━━━━━━━╯",
        "",
        f"📦 <b>ᴛᴏᴛᴀʟ sʟᴏᴛs :</b> <code>{len(ALL_SLOTS)}</code>",
        "",
        "┏━━━━━━━━━━━━━━━━━━━━━━┓",
    ]
    for slot in ALL_SLOTS:
        val = current_value(slot)
        if isinstance(val, list):
            shown = f"{len(val)} items" if val else "—"
        else:
            shown = _short(val)
        lines.append(f"┃  {slot_emoji(slot)} <code>{slot}</code> → <i>{shown}</i>")
    lines += [
        "┗━━━━━━━━━━━━━━━━━━━━━━┛",
        "",
        "⚙️ <b>ᴄʜᴀɴɢᴇ ᴀ sʟᴏᴛ :</b>",
        "   <code>/setimg help https://i.imgur.com/x.jpg</code>",
        "   <code>/setimg start https://files.catbox.moe/x.mp4</code>",
        "",
        "📎 <b>ᴏʀ ʀᴇᴘʟʏ / ᴜᴘʟᴏᴀᴅ :</b>",
        "   <i>photo/video pe reply karke</i> <code>/setimg help</code>",
        "",
        "🎯 <b>ʙᴜʟᴋ :</b>",
        "   <code>/setimg all &lt;url&gt;</code> — sab slots ek saath",
        "",
        "♻️ <b>ʀᴇsᴇᴛ :</b>",
        "   <code>/setimg reset help</code> — default wapas",
        "   <code>/setimg reset all</code> — sab default",
        "",
        "❤️‍🔥 <b>ᴘᴏᴡᴇʀᴇᴅ ʙʏ ᴅᴀʀᴋ ᴘᴀʀᴀᴅɪsᴇ</b>",
    ]
    return "\n".join(lines)


def render_slot_detail(slot: str) -> str:
    meta = IMAGE_SLOTS.get(slot)
    if not meta:
        return ""
    val = current_value(slot)
    if isinstance(val, list):
        body = "\n".join(f"   • <code>{_short(u, 60)}</code>" for u in val) or "   —"
    else:
        body = f"   <code>{_short(val, 80)}</code>"
    return (
        f"{slot_emoji(slot)} <b>{meta[1]}</b>\n\n"
        f"🔑 <b>sʟᴏᴛ :</b> <code>{slot}</code>\n"
        f"🧩 <b>ᴄᴏɴꜰɪɢ :</b> <code>{', '.join(meta[0])}</code>\n"
        f"🔗 <b>ᴄᴜʀʀᴇɴᴛ :</b>\n{body}"
    )


def slots_help_text() -> str:
    """Compact list used when an unknown slot is given."""
    names = ", ".join(f"<code>{s}</code>" for s in ALL_SLOTS)
    return f"❌ Unknown slot.\n\n✅ <b>Available slots:</b>\n{names}"
