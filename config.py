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

import re
from os import getenv
from dotenv import load_dotenv
from pyrogram import filters

# Load environment variables
load_dotenv()


def _int_env(name, default=0):
    """Read an integer env var without ever crashing the import.

    Hosts (Replit, Heroku, Docker) frequently expose secrets as empty strings.
    ``int("")`` raises ValueError during ``import config`` which kills the bot
    before logging is configured - the process then dies with no useful log.
    """
    raw = getenv(name)
    if raw is None:
        return int(default)
    raw = str(raw).strip()
    if not raw:
        return int(default)
    try:
        return int(raw)
    except (TypeError, ValueError):
        return int(default)


# Required credentials
API_ID = _int_env("API_ID") or _int_env("TELEGRAM_API_ID")
API_HASH = getenv("API_HASH") or getenv("TELEGRAM_API_HASH", "")
BOT_TOKEN = getenv("BOT_TOKEN") or getenv("TELEGRAM_BOT_TOKEN")

# Bot and owner info
OWNER_USERNAME = getenv("OWNER_USERNAME", "Dark_ParadiseX").lstrip("@")
BOT_USERNAME = getenv("BOT_USERNAME", "RosumiMusicBot").lstrip("@")
BOT_NAME = getenv("BOT_NAME", "ʀᴏsᴜᴍɪ ᴍᴜsɪᴄ ʙᴏᴛ")
ASSUSERNAME = getenv("ASSUSERNAME", "").lstrip("@")

# AI Chatbot
GROQ_API_KEY = getenv("GROQ_API_KEY") or getenv("GROW_API_KEY")
GEMINI_API_KEY = getenv("GEMINI_API_KEY", None)

# Google / YouTube Data API key (used for /tg and /spg search commands)
YOUTUBE_API_KEY = getenv("YOUTUBE_API_KEY", "")

# ShrutiAPI downloader key (used for Mini App media downloads)
SHRUTI_API_KEY = getenv("SHRUTI_API_KEY", "")


# MongoDB
MONGO_DB_URI = getenv("MONGO_DB_URI", None)

# Limits and IDs
DURATION_LIMIT_MIN = _int_env("DURATION_LIMIT", 17000)
LOGGER_ID = _int_env("LOGGER_ID", "-1005738156199")
OWNER_ID = _int_env("OWNER_ID", 8867347344)

# Heroku
HEROKU_APP_NAME = getenv("HEROKU_APP_NAME")
HEROKU_API_KEY = getenv("HEROKU_API_KEY")

# Git
UPSTREAM_REPO = getenv("UPSTREAM_REPO", "https://github.com/dhruvkumarray3-eng/DHRUV_X_RADHA")
MINIAPP_URL = getenv("MINIAPP_URL", "")
UPSTREAM_BRANCH = getenv("UPSTREAM_BRANCH", "main")
GIT_TOKEN = (
    getenv("GIT_TOKEN")
    or getenv("GITHUB_PERSONAL_ACCESS_TOKEN")
    or getenv("GITHUB_TOKEN")
)

# Support
SUPPORT_CHANNEL = getenv(
    "SUPPORT_CHANNEL", "https://t.me/DarkParadiseXNetwork"
)  # Network button
SUPPORT_CHAT = getenv(
    "SUPPORT_CHAT", "https://t.me/+hsC-N07FDhA2NmY1"
)  # My home button

# Assistant settings
AUTO_LEAVING_ASSISTANT = getenv("AUTO_LEAVING_ASSISTANT", "False")
AUTO_LEAVE_ASSISTANT_TIME = _int_env("ASSISTANT_LEAVE_TIME", 9000)

# Voice-chat idle behaviour
#   VC_IDLE_LEAVE_SECONDS : how long the assistant stays in the VC after the
#                           queue becomes empty. 0 = leave immediately.
#   AUTO_LEAVE_ON_QUEUE_EMPTY : set to True to restore the old "leave as soon
#                               as the last song ends" behaviour.
VC_IDLE_LEAVE_SECONDS = _int_env("VC_IDLE_LEAVE_SECONDS", 300)
AUTO_LEAVE_ON_QUEUE_EMPTY = getenv("AUTO_LEAVE_ON_QUEUE_EMPTY", "False")


# Server limits and configurations - These can be set based on your server configurations
SERVER_PLAYLIST_LIMIT = _int_env("SERVER_PLAYLIST_LIMIT", 3000)
PLAYLIST_FETCH_LIMIT = _int_env("PLAYLIST_FETCH_LIMIT", 2500)
SONG_DOWNLOAD_DURATION = _int_env("SONG_DOWNLOAD_DURATION", 9999999)
SONG_DOWNLOAD_DURATION_LIMIT = _int_env("SONG_DOWNLOAD_DURATION_LIMIT", 9999999)

# Spotify
SPOTIFY_CLIENT_ID = getenv("SPOTIFY_CLIENT_ID", "1c21247d714244ddbb09925dac565aed")
SPOTIFY_CLIENT_SECRET = getenv("SPOTIFY_CLIENT_SECRET", "709e1a2969664491b58200860623ef19")

# Playlist limit
PLAYLIST_FETCH_LIMIT = _int_env("PLAYLIST_FETCH_LIMIT", 25)

# Telegram file limits
TG_AUDIO_FILESIZE_LIMIT = _int_env("TG_AUDIO_FILESIZE_LIMIT", 5242880000)
TG_VIDEO_FILESIZE_LIMIT = _int_env("TG_VIDEO_FILESIZE_LIMIT", 5242880000)

# Session strings
def _clean_session(value: str | None) -> str | None:
    """Normalize copied session strings without changing their payload."""
    return re.sub(r"\s+", "", value) if value else None


# Accept the common spellings so a correctly pasted session is never ignored
# just because the variable was named differently on the host.
STRING1 = _clean_session(
    getenv("STRING_SESSION")
    or getenv("SESSION_STRING")
    or getenv("STRING1")
    or getenv("SESSION")
    or None
)
STRING2 = _clean_session(getenv("STRING_SESSION2", None))
STRING3 = _clean_session(getenv("STRING_SESSION3", None))
STRING4 = _clean_session(getenv("STRING_SESSION4", None))
STRING5 = _clean_session(getenv("STRING_SESSION5", None))
STRING6 = _clean_session(getenv("STRING_SESSION6", None))
STRING7 = _clean_session(getenv("STRING_SESSION7", None))

# Miscellaneous
BANNED_USERS = filters.user()
adminlist = {}
lyrical = {}
votemode = {}
autoclean = []
confirmer = {}

# Debugging
DEBUG_IGNORE_LOG = getenv("DEBUG_IGNORE_LOG", "False").lower() == "true"

# Additional group/channel IDs
LOG_GROUP_ID = _int_env("LOG_GROUP_ID", LOGGER_ID)
SUPPORT_GROUP = getenv("SUPPORT_GROUP", SUPPORT_CHAT)

# Image URLs
SHASHANK_IMG = getenv("SHASHANK_IMG", "https://files.catbox.moe/ky6ln3.jpg").split(",") if "," in getenv("SHASHANK_IMG", "") else [getenv("SHASHANK_IMG", "https://files.catbox.moe/ky6ln3.jpg")]

# Rotating start media (used by the /start command)
_DEFAULT_START_MEDIA = [
    "https://files.catbox.moe/etnbbi.mp4",
]
START_MEDIA = (
    [u.strip() for u in getenv("START_MEDIA", "").split(",") if u.strip()]
    if getenv("START_MEDIA", "").strip()
    else list(_DEFAULT_START_MEDIA)
)
# Existing help/reload handlers send photo messages only.
START_PICS = [u for u in START_MEDIA if not u.lower().endswith((".mp4", ".m4v", ".mov"))] or [
    "https://files.catbox.moe/xsghmf.jpg",
    "https://files.catbox.moe/ggza0a.jpg",
    "https://files.catbox.moe/4gyln0.jpg",
]

PING_VIDEO_URL = getenv("PING_VIDEO_URL", "https://files.catbox.moe/bdqzje.mp4")

START_IMG_URL = getenv("START_IMG_URL", START_MEDIA[0])
PING_IMG_URL = getenv("PING_IMG_URL", "https://files.catbox.moe/bdqzje.mp4")
PLAYLIST_IMG_URL = getenv("PLAYLIST_IMG_URL", "https://files.catbox.moe/booqz5.jpg")
STATS_IMG_URL = getenv("STATS_IMG_URL", "https://files.catbox.moe/qlq89x.jpg")
TELEGRAM_AUDIO_URL = getenv("TELEGRAM_AUDIO_URL", "https://files.catbox.moe/ifgkkl.jpg")
TELEGRAM_VIDEO_URL = getenv("TELEGRAM_VIDEO_URL", "https://files.catbox.moe/qm6b0n.jpg")
STREAM_IMG_URL = getenv("STREAM_IMG_URL", "https://files.catbox.moe/ap3m1t.png")
SOUNCLOUD_IMG_URL = getenv("SOUNCLOUD_IMG_URL", "https://files.catbox.moe/0k863e.png")
YOUTUBE_IMG_URL = getenv("YOUTUBE_IMG_URL", "https://files.catbox.moe/vp5hg5.png")
SPOTIFY_ARTIST_IMG_URL = getenv("SPOTIFY_ARTIST_IMG_URL", "https://files.catbox.moe/ky6ln3.jpg")
SPOTIFY_ALBUM_IMG_URL = getenv("SPOTIFY_ALBUM_IMG_URL", "https://files.catbox.moe/booqz5.jpg")
SPOTIFY_PLAYLIST_IMG_URL = getenv("SPOTIFY_PLAYLIST_IMG_URL", "https://files.catbox.moe/qlq89x.jpg")
GAME_BACKGROUND_URL = getenv("GAME_BACKGROUND_URL", "https://files.catbox.moe/apbxin.jpg")
WELCOME_BACKGROUND_URL = getenv("WELCOME_BACKGROUND_URL", "https://files.catbox.moe/a86v1l.png")

# ── Extra image slots (all changeable at runtime via /setimg) ──
HELP_IMG_URL = getenv("HELP_IMG_URL", "https://files.catbox.moe/xsghmf.jpg")
ABOUT_IMG_URL = getenv("ABOUT_IMG_URL", "https://files.catbox.moe/ggza0a.jpg")
SUDO_IMG_URL = getenv("SUDO_IMG_URL", "https://files.catbox.moe/56u1wc.mp4")
CHATBOT_IMG_URL = getenv("CHATBOT_IMG_URL", "https://files.catbox.moe/ky6ln3.jpg")
DOWNLOAD_IMG_URL = getenv("DOWNLOAD_IMG_URL", "https://files.catbox.moe/4gyln0.jpg")
QUEUE_IMG_URL = getenv("QUEUE_IMG_URL", "https://telegra.ph//file/6f7d35131f69951c74ee5.jpg")
WHISPER_IMG_URL = getenv("WHISPER_IMG_URL", "https://files.catbox.moe/gaz9cc.jpg")
CHATLOG_IMG_URL = getenv("CHATLOG_IMG_URL", "https://telegra.ph/file/1949480f01355b4e87d26.jpg")
UPI_IMG_URL = getenv("UPI_IMG_URL", "https://files.catbox.moe/5go4t6.jpg")
BUGS_IMG_URL = getenv("BUGS_IMG_URL", "https://telegra.ph/file/f66e5843568d4b7f2a652.jpg")
BKC_IMG_URL = getenv("BKC_IMG_URL", "https://graph.org/file/745ba3ff07c1270958588.mp4")
INLINE_IMG_URL = getenv("INLINE_IMG_URL", "https://telegra.ph/file/c5952790fa8235f499749.jpg")
NIGHTMODE_IMG_URL = getenv("NIGHTMODE_IMG_URL", "https://telegra.ph//file/06649d4d0bbf4285238ee.jpg")
FIGHT_IMG_URL = getenv("FIGHT_IMG_URL", "https://files.catbox.moe/ow4kf1.png")
BOTSCHK_IMG_URL = getenv("BOTSCHK_IMG_URL", "https://telegra.ph/file/4d303296e4fac9a40ea07.jpg")
RANK_IMG_URL = getenv("RANK_IMG_URL", "https://files.catbox.moe/qlq89x.jpg")

# Snapshot of the shipped defaults so /setimg reset can restore them.
IMAGE_DEFAULTS = {
    "start": START_IMG_URL,
    "start_pics": list(START_PICS),
    "ping": PING_IMG_URL,
    "stats": STATS_IMG_URL,
    "playlist": PLAYLIST_IMG_URL,
    "stream": STREAM_IMG_URL,
    "welcome": WELCOME_BACKGROUND_URL,
    "game": GAME_BACKGROUND_URL,
    "help": HELP_IMG_URL,
    "about": ABOUT_IMG_URL,
    "sudo": SUDO_IMG_URL,
    "chatbot": CHATBOT_IMG_URL,
    "download": DOWNLOAD_IMG_URL,
    "queue": QUEUE_IMG_URL,
    "whisper": WHISPER_IMG_URL,
    "chatlog": CHATLOG_IMG_URL,
    "upi": UPI_IMG_URL,
    "bugs": BUGS_IMG_URL,
    "bkc": BKC_IMG_URL,
    "inline": INLINE_IMG_URL,
    "nightmode": NIGHTMODE_IMG_URL,
    "fight": FIGHT_IMG_URL,
    "botschk": BOTSCHK_IMG_URL,
    "rank": RANK_IMG_URL,
    "youtube": YOUTUBE_IMG_URL,
    "soundcloud": SOUNCLOUD_IMG_URL,
    "spotify_artist": SPOTIFY_ARTIST_IMG_URL,
    "spotify_album": SPOTIFY_ALBUM_IMG_URL,
    "spotify_playlist": SPOTIFY_PLAYLIST_IMG_URL,
    "telegram_audio": TELEGRAM_AUDIO_URL,
    "telegram_video": TELEGRAM_VIDEO_URL,
    "shashank": list(SHASHANK_IMG),
}
BRAND_NAME = getenv("BRAND_NAME", "𝐃 𝚲 𝐑 𝐊  𝚸 𝚲 𝐑 𝚲 𝐃 𝚰 𝐒 𝐄❤️‍🔥")
MUST_JOIN = getenv("MUST_JOIN", "")


# Helper function
def time_to_seconds(time: str) -> int:
    return sum(int(x) * 60**i for i, x in enumerate(reversed(time.split(":"))))

# Calculate total duration limit in seconds
DURATION_LIMIT = int(time_to_seconds(f"{DURATION_LIMIT_MIN}:00"))

# Validate URLs
if SUPPORT_CHANNEL and not re.match(r"(?:http|https)://", SUPPORT_CHANNEL):
    raise SystemExit(
        "[ERROR] - Your SUPPORT_CHANNEL url is invalid. It must start with https://"
    )

if SUPPORT_CHAT and not re.match(r"(?:http|https)://", SUPPORT_CHAT):
    raise SystemExit(
        "[ERROR] - Your SUPPORT_CHAT url is invalid. It must start with https://"
    )
