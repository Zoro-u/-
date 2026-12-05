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
import os
import re
import aiofiles
import aiohttp
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
import asyncio
import yt_dlp
from config import YOUTUBE_IMG_URL, BRAND_IMAGE

# Constants
CACHE_DIR = "cache"
os.makedirs(CACHE_DIR, exist_ok=True)
_FALLBACK_THUMB = BRAND_IMAGE

PANEL_W, PANEL_H = 763, 545
PANEL_X = (1280 - PANEL_W) // 2
PANEL_Y = 88
TRANSPARENCY = 170
INNER_OFFSET = 36

THUMB_W, THUMB_H = 542, 273
THUMB_X = PANEL_X + (PANEL_W - THUMB_W) // 2
THUMB_Y = PANEL_Y + INNER_OFFSET

TITLE_X = 377
META_X = 377
TITLE_Y = THUMB_Y + THUMB_H + 10
META_Y = TITLE_Y + 45

BAR_X, BAR_Y = 388, META_Y + 45
BAR_RED_LEN = 280
BAR_TOTAL_LEN = 480

ICONS_W, ICONS_H = 522, 114
ICONS_X = PANEL_X + (PANEL_W - ICONS_W) // 2  # auto-centers based on ICONS_W
ICONS_Y = BAR_Y + 42

MAX_TITLE_WIDTH = 580

def trim_to_width(text: str, font: ImageFont.FreeTypeFont, max_w: int) -> str:
    ellipsis = "…"
    if font.getlength(text) <= max_w:
        return text
    for i in range(len(text) - 1, 0, -1):
        if font.getlength(text[:i] + ellipsis) <= max_w:
            return text[:i] + ellipsis
    return ellipsis

def _parse_iso8601_dur(iso_dur: str) -> str | None:
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", iso_dur or "")
    if not m:
        return None
    h = int(m.group(1) or 0)
    mins = int(m.group(2) or 0)
    secs = int(m.group(3) or 0)
    total = h * 3600 + mins * 60 + secs
    if total <= 0:
        return None
    if h:
        return f"{h}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def _format_views(vc: int) -> str:
    if vc >= 1_000_000_000:
        return f"{vc / 1_000_000_000:.1f}B views"
    if vc >= 1_000_000:
        return f"{vc / 1_000_000:.1f}M views"
    if vc >= 1_000:
        return f"{vc / 1_000:.1f}K views"
    return f"{vc} views" if vc > 0 else "1.2M views"


async def get_thumb(videoid: str) -> str:
    cache_path = os.path.join(CACHE_DIR, f"{videoid}_v4.png")
    if os.path.exists(cache_path):
        return cache_path

    title = "Baddie Music Track"
    thumbnail = f"https://i.ytimg.com/vi/{videoid}/hqdefault.jpg"
    duration = "03:30"
    views = "1.2M views"

    yt_key = (os.environ.get("YOUTUBE_API_KEY") or "").strip()
    fetched = False

    if yt_key:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    "https://www.googleapis.com/youtube/v3/videos",
                    params={
                        "part": "snippet,contentDetails,statistics",
                        "id": videoid,
                        "key": yt_key,
                    },
                    timeout=aiohttp.ClientTimeout(total=6),
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        items = data.get("items") or []
                        if items:
                            item = items[0]
                            snippet = item.get("snippet") or {}
                            cd = item.get("contentDetails") or {}
                            stats = item.get("statistics") or {}
                            raw_title = snippet.get("title") or title
                            title = re.sub(r"\W+", " ", raw_title).title().strip() or title
                            thumbs = snippet.get("thumbnails") or {}
                            thumbnail = (
                                (thumbs.get("maxres") or {}).get("url")
                                or (thumbs.get("high") or {}).get("url")
                                or (thumbs.get("medium") or {}).get("url")
                                or thumbnail
                            )
                            parsed_dur = _parse_iso8601_dur(cd.get("duration", ""))
                            if parsed_dur:
                                duration = parsed_dur
                            vc = int(stats.get("viewCount") or 0)
                            views = _format_views(vc)
                            fetched = True
        except Exception:
            pass

    if not fetched:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    "https://www.youtube.com/oembed",
                    params={"url": f"https://www.youtube.com/watch?v={videoid}", "format": "json"},
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        raw_title = data.get("title") or title
                        title = re.sub(r"\W+", " ", raw_title).title().strip() or title
                        thumbnail = data.get("thumbnail_url") or thumbnail
                        fetched = True
        except Exception:
            pass

    is_live = not duration or str(duration).strip().lower() in {"", "live", "live now"}
    duration_text = "Live" if is_live else duration or "03:30"

    # Download thumbnail (try primary URL, then hqdefault.jpg)
    thumb_path = os.path.join(CACHE_DIR, f"thumb{videoid}.png")
    for thumb_url in [thumbnail, f"https://i.ytimg.com/vi/{videoid}/hqdefault.jpg"]:
        if not thumb_url:
            continue
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(thumb_url, timeout=aiohttp.ClientTimeout(total=8)) as resp:
                    if resp.status == 200:
                        content = await resp.read()
                        if len(content) > 1000:
                            async with aiofiles.open(thumb_path, "wb") as f:
                                await f.write(content)
                            break
        except Exception:
            pass

    # If download failed or no URL → use fallback as base
    if not os.path.exists(thumb_path) or os.path.getsize(thumb_path) == 0:
        import shutil
        try:
            shutil.copy(_FALLBACK_THUMB, thumb_path)
        except Exception:
            return _FALLBACK_THUMB

    # Create base image
    # Use the shared Baddie Music artwork for every generated play/vplay card.
    base = Image.open(BRAND_IMAGE).resize((1280, 720)).convert("RGBA")
    bg = ImageEnhance.Brightness(base.filter(ImageFilter.BoxBlur(10))).enhance(0.6)

    # Frosted glass panel
    panel_area = bg.crop((PANEL_X, PANEL_Y, PANEL_X + PANEL_W, PANEL_Y + PANEL_H))
    overlay = Image.new("RGBA", (PANEL_W, PANEL_H), (255, 255, 255, TRANSPARENCY))
    frosted = Image.alpha_composite(panel_area, overlay)
    mask = Image.new("L", (PANEL_W, PANEL_H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, PANEL_W, PANEL_H), 50, fill=255)
    bg.paste(frosted, (PANEL_X, PANEL_Y), mask)

    # Draw details
    draw = ImageDraw.Draw(bg)
    try:
        title_font = ImageFont.truetype("SHUKLAMUSIC/assets/assets/font2.ttf", 32)
        regular_font = ImageFont.truetype("SHUKLAMUSIC/assets/assets/font.ttf", 18)
    except OSError:
        title_font = regular_font = ImageFont.load_default()

    thumb = base.resize((THUMB_W, THUMB_H))
    tmask = Image.new("L", thumb.size, 0)
    ImageDraw.Draw(tmask).rounded_rectangle((0, 0, THUMB_W, THUMB_H), 20, fill=255)
    bg.paste(thumb, (THUMB_X, THUMB_Y), tmask)

    draw.text((TITLE_X, TITLE_Y), trim_to_width(title, title_font, MAX_TITLE_WIDTH), fill="black", font=title_font)
    draw.text((META_X, META_Y), f"YouTube | {views}", fill="black", font=regular_font)

    # BADDIE MUSIC watermark — right bottom corner
    try:
        brand_font = ImageFont.truetype("SHUKLAMUSIC/assets/assets/font2.ttf", 22)
    except OSError:
        brand_font = regular_font
    brand_text = "BADDIE MUSIC \u2764\ufe0f\u200d\U0001f525"
    brand_w = int(brand_font.getlength(brand_text)) if hasattr(brand_font, 'getlength') else 230
    brand_x = 1280 - brand_w - 18
    brand_y = 720 - 42
    # Shadow for readability
    draw.text((brand_x + 2, brand_y + 2), brand_text, fill=(0, 0, 0, 180), font=brand_font)
    draw.text((brand_x, brand_y), brand_text, fill=(255, 255, 255), font=brand_font)

    # Progress bar
    draw.line([(BAR_X, BAR_Y), (BAR_X + BAR_RED_LEN, BAR_Y)], fill="red", width=6)
    draw.line([(BAR_X + BAR_RED_LEN, BAR_Y), (BAR_X + BAR_TOTAL_LEN, BAR_Y)], fill="gray", width=5)
    draw.ellipse([(BAR_X + BAR_RED_LEN - 7, BAR_Y - 7), (BAR_X + BAR_RED_LEN + 7, BAR_Y + 7)], fill="red")

    draw.text((BAR_X, BAR_Y + 15), "00:00", fill="black", font=regular_font)
    end_text = "Live" if is_live else duration_text
    draw.text((BAR_X + BAR_TOTAL_LEN - (90 if is_live else 60), BAR_Y + 15), end_text, fill="red" if is_live else "black", font=regular_font)

    # Icons
    icons_path = "SHUKLAMUSIC/assets/assets/play_icons.png"
    if os.path.isfile(icons_path):
        ic = Image.open(icons_path).resize((ICONS_W, ICONS_H)).convert("RGBA")
        # Preserve original colors (red/green/blue button backgrounds)
        bg.paste(ic, (ICONS_X, ICONS_Y), ic)

    # Cleanup and save
    try:
        os.remove(thumb_path)
    except OSError:
        pass

    bg.save(cache_path)
    return cache_path