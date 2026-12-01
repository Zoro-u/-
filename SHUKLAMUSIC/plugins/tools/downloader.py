import os
import re
import tempfile

import aiohttp
from pyrogram import filters
from pyrogram.types import Message

from SHUKLAMUSIC import LOGGER, app
from SHUKLAMUSIC.utils.logger import action_logs

_API_ENDPOINT = "https://allvideodownloader.cc/wp-json/aio-dl/video-data/"
_API_TOKEN = "c99f113fab0762d216b4545e5c3d615eefb30f0975fe107caab629d17e51b52d"


def _quality_rank(media: dict) -> int:
    q = (media.get("quality") or media.get("extension") or "").lower()
    if "1080" in q:
        return 100
    if "720" in q:
        return 90
    if "480" in q:
        return 70
    if "360" in q:
        return 50
    try:
        return int("".join(filter(str.isdigit, q)) or "0")
    except Exception:
        return 0


async def _download_via_api(url: str, msg) -> str | None:
    """Fallback downloader for non-YouTube links. Returns a local file path."""
    payload = {"url": url, "token": _API_TOKEN}
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "User-Agent": "Mozilla/5.0 (Linux; Android 14)",
    }
    tmp_dir = tempfile.mkdtemp(prefix="vid_")
    out_path = os.path.join(tmp_dir, "video.mp4")

    timeout = aiohttp.ClientTimeout(total=120)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(_API_ENDPOINT, data=payload, headers=headers) as r:
            if r.status != 200:
                LOGGER(__name__).warning(f"[/vid] api HTTP {r.status}")
                return None
            data = await r.json(content_type=None)

        medias = data.get("medias") or []
        if not medias:
            LOGGER(__name__).warning("[/vid] api returned no medias")
            return None

        best = sorted(medias, key=_quality_rank, reverse=True)[0]
        video_link = best.get("url")
        if not video_link:
            return None

        await msg.edit("⬇️ ᴅᴏᴡɴʟᴏᴀᴅɪɴɢ ᴠɪᴅᴇᴏ...")
        async with session.get(video_link) as v:
            if v.status != 200:
                LOGGER(__name__).warning(f"[/vid] media HTTP {v.status}")
                return None
            with open(out_path, "wb") as f:
                async for chunk in v.content.iter_chunked(262144):
                    f.write(chunk)

    if os.path.exists(out_path) and os.path.getsize(out_path) > 10_000:
        return out_path
    return None


@app.on_message(filters.command("vid"))
async def video_downloader(_, message: Message):
    if len(message.command) < 2:
        return await message.reply_text(
            "❌ ᴘʟᴇᴀsᴇ ᴘʀᴏᴠɪᴅᴇ ᴀ ᴠɪᴅᴇᴏ ᴜʀʟ.\n\n"
            "ᴇxᴀᴍᴘʟᴇ:\n<code>/vid https://youtu.be/xxxxxxxxxxx</code>"
        )

    video_url = message.text.split(None, 1)[1].strip()
    if not re.match(r"^https?://", video_url):
        return await message.reply_text("❌ ɪɴᴠᴀʟɪᴅ ᴜʀʟ. ɪᴛ ᴍᴜsᴛ sᴛᴀʀᴛ ᴡɪᴛʜ http:// ᴏʀ https://")

    msg = await message.reply("🔍 ғᴇᴛᴄʜɪɴɢ ᴠɪᴅᴇᴏ...")
    out_file = None
    try:
        LOGGER(__name__).info(
            f"[/vid] user={getattr(message.from_user, 'id', None)} url={video_url}"
        )

        # ── 1. YouTube (and friends) → our own yt-dlp pipeline (1080p mp4) ──
        if re.search(r"(youtube\.com|youtu\.be)", video_url):
            from SHUKLAMUSIC.platforms.Youtube import download_video

            await msg.edit("⬇️ ᴅᴏᴡɴʟᴏᴀᴅɪɴɢ ʜᴅ ᴠɪᴅᴇᴏ...")
            out_file = await download_video(video_url)

        # ── 2. Everything else → API fallback ──
        if not out_file:
            out_file = await _download_via_api(video_url, msg)

        if not out_file or not os.path.exists(out_file) or os.path.getsize(out_file) == 0:
            LOGGER(__name__).warning(f"[/vid] download failed for {video_url}")
            return await msg.edit(
                "❌ ᴠɪᴅᴇᴏ ᴅᴏᴡɴʟᴏᴀᴅ ғᴀɪʟᴇᴅ.\n\n"
                "ᴘᴏssɪʙʟᴇ ʀᴇᴀsᴏɴs: ᴘʀɪᴠᴀᴛᴇ/ᴀɢᴇ-ʀᴇsᴛʀɪᴄᴛᴇᴅ ᴠɪᴅᴇᴏ, ɢᴇᴏ-ʙʟᴏᴄᴋ, "
                "ᴏʀ ᴜɴsᴜᴘᴘᴏʀᴛᴇᴅ sɪᴛᴇ."
            )

        await msg.edit("📤 ᴜᴘʟᴏᴀᴅɪɴɢ ᴠɪᴅᴇᴏ...")
        await app.send_video(
            chat_id=message.chat.id,
            video=out_file,
            caption="🎬 <b>ᴠɪᴅᴇᴏ ʀᴇᴀᴅʏ</b> ✅",
            supports_streaming=True,
        )
        LOGGER(__name__).info(f"[/vid] delivered {out_file} to {message.chat.id}")
        try:
            await action_logs(message, "🎬 ᴠɪᴅᴇᴏ ᴅᴏᴡɴʟᴏᴀᴅ", f"url={video_url}")
        except Exception:
            pass
    except Exception as e:
        LOGGER(__name__).error(f"[/vid] failed: {type(e).__name__}: {e}")
        try:
            await msg.edit(
                f"❌ ᴇʀʀᴏʀ: <code>{type(e).__name__}: {str(e)[:200]}</code>"
            )
        except Exception:
            pass
    finally:
        try:
            await msg.delete()
        except Exception:
            pass
