# ---------------------------------------------------------------
# 🔸 ShrutiMusic Api Youtube.py file.
# 🔹 Developed & Maintained by: Nand Yaduvanshi (https://github.com/NoxxOP)
# 📅 Copyright © 2025 – All Rights Reserved
# ❤️ Made with dedication and love by NoxxOP & itzshukla
# ---------------------------------------------------------------

import asyncio
import logging
import os
import re
from typing import Union
from urllib.parse import parse_qs, urlparse
import yt_dlp
import aiohttp as _aiohttp_module

_LOGGER = logging.getLogger(__name__)

# ── YouTube Data API v3 helpers ───────────────────────────────────────────────
try:
    from config import YOUTUBE_API_KEY as _YT_API_KEY
except Exception:
    _YT_API_KEY = ""

_YT_API_BASE = "https://www.googleapis.com/youtube/v3"


def _iso_to_min(iso: str) -> str:
    """Convert ISO 8601 duration (PT3M45S) → 'MM:SS' string."""
    h = int((re.search(r'(\d+)H', iso) or type('', (), {'group': lambda s, n: 0})()).group(1) or 0)
    m = int((re.search(r'(\d+)M', iso) or type('', (), {'group': lambda s, n: 0})()).group(1) or 0)
    s = int((re.search(r'(\d+)S', iso) or type('', (), {'group': lambda s, n: 0})()).group(1) or 0)
    total = h * 3600 + m * 60 + s
    mm, ss = divmod(total, 60)
    return f"{mm}:{ss:02d}"


def _youtube_video_id(value: str):
    """Extract a YouTube video id from a URL or an already-normalized id."""
    if not value:
        return None
    value = str(value).strip()
    if re.fullmatch(r"[\w-]{11}", value):
        return value
    try:
        parsed = urlparse(value)
        host = (parsed.netloc or "").lower().split(":")[0]
        if host == "youtu.be":
            candidate = parsed.path.strip("/").split("/")[0]
        elif host.endswith("youtube.com") or host.endswith("youtube-nocookie.com"):
            candidate = parse_qs(parsed.query).get("v", [None])[0]
            if not candidate:
                parts = parsed.path.strip("/").split("/")
                if len(parts) >= 2 and parts[0] in {"shorts", "live", "embed"}:
                    candidate = parts[1]
        else:
            candidate = None
        return candidate if candidate and re.fullmatch(r"[\w-]{11}", candidate) else None
    except Exception:
        return None


def _download_video_id(value: str):
    """Return a safe YouTube ID for downloader/cache paths.

    Downloaders receive both normalized IDs and user-supplied URLs.  Keeping
    the URL out of filenames also makes youtu.be, /shorts/ and /live/ links
    behave the same as regular watch URLs.
    """
    value = str(value or "").strip()
    return _youtube_video_id(value) or (
        value if re.fullmatch(r"[\w-]{3,}", value) else None
    )


def _is_media_response(content_type: str, media_type: str) -> bool:
    """Accept providers that label streamed media as generic binary data.

    ShrutiAPI has returned both a specific media type and
    ``application/octet-stream`` over time. Rejecting the latter makes valid
    VPlay downloads fail before the response is even written to disk.
    """
    normalized = (content_type or "").split(";", 1)[0].strip().lower()
    return normalized.startswith(f"{media_type}/") or normalized in {
        "application/octet-stream",
        "binary/octet-stream",
        "",
    }


async def _yt_api_video(video_id: str) -> list:
    """Fetch direct video metadata without using the search endpoint."""
    if not _YT_API_KEY:
        return []
    try:
        async with _aiohttp_module.ClientSession() as session:
            async with session.get(
                f"{_YT_API_BASE}/videos",
                params={
                    "part": "snippet,contentDetails",
                    "id": video_id,
                    "key": _YT_API_KEY,
                },
                timeout=_aiohttp_module.ClientTimeout(total=10),
            ) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
        item = (data.get("items") or [None])[0]
        if not item:
            return []
        snippet = item.get("snippet") or {}
        duration = (item.get("contentDetails") or {}).get("duration", "PT0S")
        thumb = (
            snippet.get("thumbnails", {}).get("high", {}).get("url")
            or snippet.get("thumbnails", {}).get("default", {}).get("url")
            or f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
        )
        return [{
            "title": snippet.get("title") or "Unknown",
            "link": f"https://www.youtube.com/watch?v={video_id}",
            "vidid": video_id,
            "duration_min": _iso_to_min(duration),
            "thumb": thumb,
        }]
    except Exception as exc:
        _LOGGER.warning(f"[YT API video] failed for '{video_id}': {exc}")
        return []


async def _oembed_track(link: str):
    """Return minimal metadata when YouTube search/extraction is temporarily blocked."""
    video_id = _youtube_video_id(link)
    if not video_id:
        return None
    watch_url = f"https://www.youtube.com/watch?v={video_id}"
    try:
        async with _aiohttp_module.ClientSession() as session:
            async with session.get(
                "https://www.youtube.com/oembed",
                params={"url": watch_url, "format": "json"},
                timeout=_aiohttp_module.ClientTimeout(total=10),
            ) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
        return {
            "title": data.get("title") or "Unknown",
            "link": watch_url,
            "vidid": video_id,
            "duration_min": "0:00",
            "thumb": data.get("thumbnail_url")
            or f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
        }
    except Exception as exc:
        _LOGGER.warning(f"[YouTube oEmbed] failed for '{video_id}': {exc}")
        return None


async def _yt_api_search(query: str, max_results: int = 10) -> list:
    """Search via YouTube Data API v3. Returns list of track dicts."""
    if not _YT_API_KEY:
        return []
    direct_id = _youtube_video_id(query)
    if direct_id:
        return await _yt_api_video(direct_id)
    try:
        async with _aiohttp_module.ClientSession() as session:
            async with session.get(
                f"{_YT_API_BASE}/search",
                params={
                    "part": "snippet",
                    "q": query,
                    "type": "video",
                    "maxResults": max_results,
                    "key": _YT_API_KEY,
                },
                timeout=_aiohttp_module.ClientTimeout(total=10),
            ) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
            items = data.get("items") or []
            if not items:
                return []
            # Fetch durations in one batch call
            ids = ",".join(it["id"]["videoId"] for it in items)
            async with session.get(
                f"{_YT_API_BASE}/videos",
                params={"part": "contentDetails", "id": ids, "key": _YT_API_KEY},
                timeout=_aiohttp_module.ClientTimeout(total=10),
            ) as resp2:
                dur_map = {}
                if resp2.status == 200:
                    vdata = await resp2.json()
                    dur_map = {
                        v["id"]: _iso_to_min(v["contentDetails"]["duration"])
                        for v in (vdata.get("items") or [])
                    }
            results = []
            for it in items:
                vid = it["id"]["videoId"]
                sn = it["snippet"]
                thumb = (
                    sn.get("thumbnails", {}).get("high", {}).get("url")
                    or sn.get("thumbnails", {}).get("default", {}).get("url")
                    or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
                )
                results.append({
                    "title": sn["title"],
                    "link": f"https://www.youtube.com/watch?v={vid}",
                    "vidid": vid,
                    "duration_min": dur_map.get(vid, "0:00"),
                    "thumb": thumb,
                })
            return results
    except Exception as exc:
        _LOGGER.warning(f"[YT API search] failed for '{query}': {exc}")
        return []


# Cookies: prefer root-level cookies.txt, fall back to assets/cookies.txt
_ROOT_COOKIES = os.path.join(os.path.dirname(__file__), "..", "..", "cookies.txt")
_ASSET_COOKIES = os.path.join(os.path.dirname(__file__), "..", "assets", "cookies.txt")


def _cookies_file():
    for p in (_ROOT_COOKIES, _ASSET_COOKIES):
        if os.path.exists(p) and os.path.getsize(p) > 50:
            return p
    return None


def _base_ydl_opts(**extra):
    """Return a yt-dlp options dict with anti-bot extractor args and cookies.

    Uses format 18 (360p combined H.264+AAC) as the first choice because it
    is served over plain HTTPS and does not require SABR tokens or PO tokens.
    Falls back to bestaudio for videos that don't carry format 18.
    The `android` client exposes format 18; `mweb` provides its config download
    so DO NOT add skip=configs here.
    """
    opts = {
        "quiet": True,
        "no_warnings": True,
        "nocheckcertificate": True,
        "geo_bypass": True,
        # Format 18 = 360p combined H.264+AAC (no PO token needed from mweb/tv_embedded).
        # bestaudio fallbacks used when format 18 is absent.
        # Format 18 = 360p combined H.264+AAC (no PO token needed from tv_embedded).
        # Falls back to bestaudio when format 18 is unavailable.
        "format": "18/bestaudio[ext=m4a]/bestaudio/best",
        "extractor_args": {
            "youtube": {
                # tv_embedded does NOT require GVS PO tokens — safest client in 2026.
                # mweb as secondary fallback; android as last resort for format 18.
                "player_client": ["tv_embedded", "mweb", "android"],
            }
        },
    }
    cookies = _cookies_file()
    if cookies:
        opts["cookiefile"] = cookies
    opts.update(extra)
    return opts
from pyrogram.enums import MessageEntityType
from pyrogram.types import Message
from py_yt import VideosSearch, Playlist
import aiohttp

API_URL = os.environ.get("API_URL", "https://api01.shrutibots.site")

# This is separate from YOUTUBE_API_KEY: YouTube Data API only provides
# metadata/search and cannot authorize media downloads.
API_KEY = (
    os.environ.get("SHRUTI_API_KEY")
    or os.environ.get("API_KEY")
    or ""
).strip()

DOWNLOAD_DIR = "downloads"


def time_to_seconds(time):
    stringt = str(time)
    return sum(int(x) * 60 ** i for i, x in enumerate(reversed(stringt.split(":"))))


# ── Conversion lock: prevents two coroutines converting the same file ──
import threading as _threading
_conv_locks: dict = {}
_conv_lock_guard = _threading.Lock()


def _get_conv_lock(path: str):
    with _conv_lock_guard:
        if path not in _conv_locks:
            _conv_locks[path] = asyncio.Lock()
        return _conv_locks[path]


def _wav_path(mp3: str) -> str:
    return mp3.replace(".mp3", ".wav")


def _tmp_wav_path(mp3: str) -> str:
    return mp3.replace(".mp3", ".wav.tmp")


async def _convert_to_wav(mp3_path: str) -> str:
    """
    Pre-convert MP3 → 48 kHz stereo PCM WAV so pytgcalls streams with
    zero decode overhead (only Opus encode needed during playback).
    Uses a .tmp file + atomic rename to prevent partial-file reads.
    """
    wav  = _wav_path(mp3_path)
    tmp  = _tmp_wav_path(mp3_path)

    # Fast path – WAV already ready
    if os.path.exists(wav) and os.path.getsize(wav) > 0:
        return wav

    # Serialise per-file so two callers don't race
    lock = _get_conv_lock(mp3_path)
    async with lock:
        # Re-check after acquiring lock
        if os.path.exists(wav) and os.path.getsize(wav) > 0:
            return wav

        # Clean up any leftover .tmp
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except Exception:
                pass

        try:
            proc = await asyncio.create_subprocess_exec(
                "ffmpeg", "-y",
                "-threads", "0",          # multi-threaded decode
                "-i", mp3_path,
                "-ar", "48000",           # match pytgcalls AudioQuality.HIGH
                "-ac", "2",               # stereo
                "-acodec", "pcm_s16le",   # raw PCM – zero decode overhead during stream
                "-map_metadata", "-1",    # strip tags (smaller, faster seek)
                "-f", "wav",
                tmp,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await proc.wait()

            if os.path.exists(tmp) and os.path.getsize(tmp) > 0:
                os.replace(tmp, wav)       # atomic rename
                return wav
        except Exception:
            pass
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except Exception:
                    pass

    return mp3_path   # fallback: stream MP3 if conversion failed


def _cleanup_wav_cache(keep: int = 25) -> None:
    """
    Keep only the <keep> most-recently-used WAV files.
    Called asynchronously so it never blocks the event loop.
    """
    try:
        wavs = [
            os.path.join(DOWNLOAD_DIR, f)
            for f in os.listdir(DOWNLOAD_DIR)
            if f.endswith(".wav")
        ]
        if len(wavs) <= keep:
            return
        # Sort oldest-accessed first
        wavs.sort(key=lambda p: os.path.getatime(p))
        for old in wavs[: len(wavs) - keep]:
            try:
                os.remove(old)
                # Also remove matching .mp3 to free space
                mp3 = old.replace(".wav", ".mp3")
                if os.path.exists(mp3):
                    os.remove(mp3)
            except Exception:
                pass
    except Exception:
        pass


import base64
import glob as _glob
import json as _json
import sys


def _decrypt_saavn_url(enc_url: str) -> str:
    from Crypto.Cipher import DES
    cipher = DES.new(b"38346591", DES.MODE_ECB)
    raw = cipher.decrypt(base64.b64decode(enc_url.strip()))
    pad_len = raw[-1]
    dec = raw[:-pad_len].decode("utf-8")
    return dec.replace("_96.mp4", "_320.mp4").replace("_160.mp4", "_320.mp4")


def _clean_search_title(raw_title: str) -> str:
    cleaned = re.sub(r"[\(\[\{].*?[\)\]\}]", " ", raw_title or "")
    cleaned = re.sub(
        r"(?i)\b(official\s*(music\s*)?video|full\s*video|lyric(al|s)?(\s*video)?|audio|hd|4k|8k|remastered|season\s*\d+)\b",
        " ",
        cleaned,
    )
    cleaned = re.sub(r"[|•\-–—_:/\\]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or (raw_title or "").strip()


async def _resolve_track_title(video_id: str, title_hint: str = None) -> str:
    if title_hint and len(str(title_hint).strip()) > 2:
        return str(title_hint).strip()
    items = await _yt_api_video(video_id)
    if items and items[0].get("title"):
        return items[0]["title"]
    oem = await _oembed_track(video_id)
    if oem and oem.get("title"):
        return oem["title"]
    return ""


async def _download_from_jiosaavn(title: str, target_path: str) -> bool:
    clean = _clean_search_title(title)
    if not clean:
        return False
    words_raw = [w for w in re.findall(r"[A-Za-z0-9]+", clean) if len(w) >= 2]
    words_low = [w.lower() for w in words_raw if len(w) >= 3]
    primary_word = words_low[0] if words_low else ""

    candidate_queries = []
    if len(words_raw) >= 3:
        candidate_queries.append(" ".join(words_raw[:3]))
    if len(words_raw) >= 2:
        q2 = " ".join(words_raw[:2])
        if q2 not in candidate_queries:
            candidate_queries.append(q2)
    if clean not in candidate_queries:
        candidate_queries.append(clean)

    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        async with aiohttp.ClientSession(headers=headers) as session:
            for query_str in candidate_queries:
                async with session.get(
                    "https://www.jiosaavn.com/api.php",
                    params={
                        "__call": "search.getResults",
                        "_format": "json",
                        "_marker": "0",
                        "api_version": "4",
                        "ctx": "web6dot0",
                        "q": query_str,
                        "p": "1",
                        "n": "5",
                    },
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    if resp.status != 200:
                        continue
                    data = _json.loads(await resp.text())
                results = data.get("results") or []
                for item in results:
                    stitle = (item.get("title") or item.get("song") or "").lower()
                    if primary_word and primary_word not in stitle:
                        continue
                    enc = (item.get("more_info") or {}).get("encrypted_media_url") or item.get("encrypted_media_url")
                    if not enc:
                        continue
                    media_url = _decrypt_saavn_url(enc)
                    tmp_saavn = target_path + ".saavn"
                    for candidate_url in (media_url, media_url.replace("_320.mp4", "_160.mp4")):
                        async with session.get(
                            candidate_url,
                            timeout=aiohttp.ClientTimeout(total=25),
                        ) as dresp:
                            if dresp.status == 200:
                                with open(tmp_saavn, "wb") as f:
                                    async for chunk in dresp.content.iter_chunked(131072):
                                        f.write(chunk)
                                if os.path.exists(tmp_saavn) and os.path.getsize(tmp_saavn) > 50_000:
                                    os.replace(tmp_saavn, target_path)
                                    _LOGGER.info(f"[download_song] Downloaded via JioSaavn 320kbps: {query_str}")
                                    return True
                    if os.path.exists(tmp_saavn):
                        try:
                            os.remove(tmp_saavn)
                        except Exception:
                            pass
    except Exception as exc:
        _LOGGER.warning(f"[download_song] JioSaavn fallback error for '{clean}': {exc}")
    return False


async def _download_from_soundcloud(title: str, target_path: str) -> bool:
    clean = _clean_search_title(title)
    if not clean:
        return False
    tmp_sc = target_path + ".sc"
    try:
        for search_spec, extra_flags in (
            (f"scsearch4:{clean}", ["--match-filter", "duration > 45", "--max-downloads", "1"]),
            (f"scsearch1:{clean}", []),
        ):
            sc_args = [
                sys.executable, "-m", "yt_dlp",
                "-f", "bestaudio/best",
                "--concurrent-fragments", "8",
                "--no-playlist",
                "--no-check-certificate",
                "--geo-bypass",
                *extra_flags,
                "-o", f"{tmp_sc}.%(ext)s",
                search_spec,
            ]
            proc = await asyncio.create_subprocess_exec(
                *sc_args,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
            _, stderr_data = await asyncio.wait_for(proc.communicate(), timeout=90)
            for candidate in _glob.glob(tmp_sc + "*"):
                if os.path.exists(candidate) and os.path.getsize(candidate) > 50_000:
                    os.replace(candidate, target_path)
                    _LOGGER.info(f"[download_song] Downloaded via SoundCloud fallback: {clean}")
                    return True
            if proc.returncode not in (0, 101) and stderr_data:
                _LOGGER.warning(
                    f"[download_song] SoundCloud yt-dlp exited {proc.returncode}: "
                    + stderr_data.decode(errors="replace")[-300:]
                )
    except Exception as exc:
        _LOGGER.warning(f"[download_song] SoundCloud fallback exception for '{clean}': {exc}")
    finally:
        for f in _glob.glob(tmp_sc + "*"):
            try:
                os.remove(f)
            except Exception:
                pass
    return False


async def _download_video_from_dailymotion(title: str, target_path: str) -> bool:
    clean = _clean_search_title(title)
    if not clean:
        return False
    words_raw = [w for w in re.findall(r"[A-Za-z0-9]+", clean) if len(w) >= 2]
    words_low = [w.lower() for w in words_raw if len(w) >= 3]
    primary_word = words_low[0] if words_low else ""
    secondary_word = words_low[1] if len(words_low) > 1 else ""
    query_str = " ".join(words_raw[:4]) if words_raw else clean

    tmp_dm = target_path + ".dm"
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.get(
                "https://api.dailymotion.com/videos",
                params={
                    "search": f"{query_str} song",
                    "limit": "6",
                    "fields": "id,title,duration,url",
                },
                timeout=aiohttp.ClientTimeout(total=6),
            ) as resp:
                if resp.status != 200:
                    return False
                data = _json.loads(await resp.text())
        for item in data.get("list") or []:
            vtitle = (item.get("title") or "").lower()
            vdur = int(item.get("duration") or 0)
            vurl = item.get("url")
            if not vurl or vdur < 60 or vdur > 540:
                continue
            if primary_word and primary_word not in vtitle:
                continue
            if secondary_word and secondary_word not in vtitle and "song" not in vtitle and "video" not in vtitle:
                continue
            dm_args = [
                sys.executable, "-m", "yt_dlp",
                "-f", "best[height<=720][ext=mp4]/best[ext=mp4]/best",
                "--concurrent-fragments", "8",
                "--no-playlist",
                "--no-check-certificate",
                "-o", tmp_dm,
                vurl,
            ]
            proc = await asyncio.create_subprocess_exec(
                *dm_args,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
            await asyncio.wait_for(proc.communicate(), timeout=25)
            for candidate in [tmp_dm, tmp_dm + ".mp4"] + _glob.glob(tmp_dm + "*"):
                if os.path.exists(candidate) and os.path.getsize(candidate) > 100_000:
                    os.replace(candidate, target_path)
                    _LOGGER.info(f"[download_video] Downloaded real music video via Dailymotion: {query_str}")
                    return True
    except Exception as exc:
        _LOGGER.warning(f"[download_video] Dailymotion fallback error for '{clean}': {exc}")
    finally:
        for f in _glob.glob(tmp_dm + "*"):
            try:
                os.remove(f)
            except Exception:
                pass
    return False


async def download_song(link: str, title_hint: str = None) -> str:
    video_id = _download_video_id(link)
    if not video_id or len(video_id) < 3:
        return None

    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    mp3_path = os.path.join(DOWNLOAD_DIR, f"{video_id}.mp3")
    wav_path = _wav_path(mp3_path)

    # ── 1. Return cached WAV (lag-free stream, zero conversion wait) ──
    if os.path.exists(wav_path) and os.path.getsize(wav_path) > 0:
        return wav_path

    # ── 2. Download MP3/M4A if not already cached ──
    if not (os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 50_000):
        downloaded = False

        # ── 2a. Try ShrutiAPI if configured ──
        if API_KEY:
            for attempt in range(2):
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.get(
                            f"{API_URL}/download",
                            params={"url": video_id, "type": "audio", "api_key": API_KEY},
                            timeout=aiohttp.ClientTimeout(total=15),
                        ) as resp:
                            if resp.status != 200:
                                break
                            content_type = resp.content_type or ""
                            if not _is_media_response(content_type, "audio"):
                                break
                            tmp_dl = mp3_path + ".dl"
                            with open(tmp_dl, "wb") as f:
                                async for chunk in resp.content.iter_chunked(131072):
                                    f.write(chunk)
                            if os.path.exists(tmp_dl) and os.path.getsize(tmp_dl) > 50_000:
                                os.replace(tmp_dl, mp3_path)
                                downloaded = True
                                break
                            if os.path.exists(tmp_dl):
                                os.remove(tmp_dl)
                except Exception:
                    if os.path.exists(mp3_path + ".dl"):
                        try:
                            os.remove(mp3_path + ".dl")
                        except Exception:
                            pass
                    if attempt == 0:
                        await asyncio.sleep(1)

        # ── 2b. Fast JioSaavn 320kbps & SoundCloud (completes in ~1.5s without YouTube IP blocks) ──
        if not downloaded or not (os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 20_000):
            track_title = await _resolve_track_title(video_id, title_hint=title_hint)
            if track_title:
                downloaded = await _download_from_jiosaavn(track_title, mp3_path)
                if not downloaded:
                    downloaded = await _download_from_soundcloud(track_title, mp3_path)

        # ── 2c. Fallback to direct YouTube yt-dlp (short timeout so it never hangs) ──
        if not downloaded or not (os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 20_000):
            yt_url = f"https://www.youtube.com/watch?v={video_id}" if "youtube" not in link else link
            tmp_ytdl = mp3_path + ".ytdl"
            try:
                _ytdlp_args = [
                    sys.executable, "-m", "yt_dlp",
                    "--js-runtimes", "node",
                    "-f", "bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best",
                    "--concurrent-fragments", "8",
                    "--no-playlist",
                    "--extractor-args", "youtube:player_client=android_vr,mweb,tv",
                    "--no-check-certificate",
                    "--geo-bypass",
                ]
                _cookies = _cookies_file()
                if _cookies:
                    _ytdlp_args += ["--cookies", _cookies]
                _ytdlp_args += ["-o", f"{tmp_ytdl}.%(ext)s", yt_url]
                proc = await asyncio.create_subprocess_exec(
                    *_ytdlp_args,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.PIPE,
                )
                await asyncio.wait_for(proc.communicate(), timeout=18)
                for candidate in _glob.glob(tmp_ytdl + "*"):
                    if os.path.exists(candidate) and os.path.getsize(candidate) > 10_000:
                        os.replace(candidate, mp3_path)
                        downloaded = True
                        break
            except Exception as _ytdl_exc:
                _LOGGER.warning(f"[download_song] yt-dlp exception for {video_id}: {_ytdl_exc}")
            finally:
                for f in _glob.glob(tmp_ytdl + "*"):
                    try:
                        os.remove(f)
                    except Exception:
                        pass

        if not downloaded or not (os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 0):
            return None

    # ── 3. Pre-convert to WAV (blocks only for conversion, not download) ──
    result = await _convert_to_wav(mp3_path)

    # ── 4. Background cache housekeeping (non-blocking) ──
    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, _cleanup_wav_cache, 25)

    return result


async def download_video(link: str, title_hint: str = None) -> str:
    video_id = _download_video_id(link)
    if not video_id or len(video_id) < 3:
        return None

    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    file_path = os.path.join(DOWNLOAD_DIR, f"{video_id}.mp4")
    if os.path.exists(file_path) and os.path.getsize(file_path) > 50_000:
        return file_path

    yt_url = f"https://www.youtube.com/watch?v={video_id}"
    downloaded = False

    # ── 1. Try ShrutiAPI when configured ──
    if API_KEY:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{API_URL}/download",
                    params={"url": video_id, "type": "video", "api_key": API_KEY},
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as resp:
                    if resp.status == 200:
                        content_type = resp.content_type or ""
                        if _is_media_response(content_type, "video"):
                            tmp_dl = file_path + ".dl"
                            with open(tmp_dl, "wb") as f:
                                async for chunk in resp.content.iter_chunked(131072):
                                    f.write(chunk)
                            if os.path.exists(tmp_dl) and os.path.getsize(tmp_dl) > 100_000:
                                os.replace(tmp_dl, file_path)
                                downloaded = True
                            elif os.path.exists(tmp_dl):
                                os.remove(tmp_dl)
        except Exception as exc:
            _LOGGER.warning(f"[download_video] downloader API error: {exc}")

    # ── 2. Try Dailymotion Official Music Video (real moving 720p video, ~4s) ──
    track_title = await _resolve_track_title(video_id, title_hint=title_hint)
    if not downloaded and track_title:
        downloaded = await _download_video_from_dailymotion(track_title, file_path)

    # ── 3. Try direct YouTube yt-dlp if cookies are configured (short 15s timeout) ──
    if not downloaded and _cookies_file():
        tmp_ytdl = file_path + ".ytdl"
        try:
            _ytdlp_args = [
                sys.executable, "-m", "yt_dlp",
                "--js-runtimes", "node",
                "-f", "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                "--merge-output-format", "mp4",
                "--concurrent-fragments", "8",
                "--no-playlist",
                "--cookies", _cookies_file(),
                "--no-check-certificate",
                "--geo-bypass",
                "-o", tmp_ytdl,
                yt_url,
            ]
            proc = await asyncio.create_subprocess_exec(
                *_ytdlp_args,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
            await asyncio.wait_for(proc.communicate(), timeout=15)
            for candidate in [tmp_ytdl, tmp_ytdl + ".mp4"] + _glob.glob(tmp_ytdl + "*"):
                if os.path.exists(candidate) and os.path.getsize(candidate) > 50_000:
                    os.replace(candidate, file_path)
                    downloaded = True
                    break
        except Exception:
            pass
        finally:
            for f in _glob.glob(tmp_ytdl + "*"):
                try:
                    os.remove(f)
                except Exception:
                    pass

    # ── 4. Guaranteed Fallback: Synthesize 720p H.264 MP4 from 320kbps Audio + HD Thumbnail (~2s) ──
    if not downloaded:
        try:
            audio_file = await download_song(link, title_hint=track_title or title_hint)
            mp3_candidate = os.path.join(DOWNLOAD_DIR, f"{video_id}.mp3")
            src_audio = mp3_candidate if (os.path.exists(mp3_candidate) and os.path.getsize(mp3_candidate) > 20_000) else audio_file
            if src_audio and os.path.exists(src_audio):
                from SHUKLAMUSIC.utils.thumbnails import get_thumb
                thumb_path = await get_thumb(video_id)
                tmp_mp4 = file_path + ".synth.mp4"
                proc = await asyncio.create_subprocess_exec(
                    "ffmpeg", "-y",
                    "-threads", "0",
                    "-loop", "1",
                    "-framerate", "12",
                    "-i", thumb_path,
                    "-i", src_audio,
                    "-c:v", "libx264",
                    "-preset", "ultrafast",
                    "-tune", "stillimage",
                    "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
                    "-r", "12",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    "-shortest",
                    tmp_mp4,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                await asyncio.wait_for(proc.communicate(), timeout=45)
                if os.path.exists(tmp_mp4) and os.path.getsize(tmp_mp4) > 50_000:
                    os.replace(tmp_mp4, file_path)
                    _LOGGER.info(f"[download_video] Synthesized 720p H.264 MP4 video for {video_id}")
                    downloaded = True
        except Exception as exc:
            _LOGGER.warning(f"[download_video] synth video fallback failed for {video_id}: {exc}")

    if downloaded and os.path.exists(file_path) and os.path.getsize(file_path) > 0:
        return file_path
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
        except Exception:
            pass
    return None


class YouTubeAPI:
    def __init__(self):
        self.base = "https://www.youtube.com/watch?v="
        self.regex = r"(?:youtube\.com|youtu\.be)"
        self.status = "https://www.youtube.com/oembed?url="
        self.listbase = "https://youtube.com/playlist?list="
        self.reg = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")

    async def exists(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        return bool(re.search(self.regex, link))

    async def url(self, message_1: Message) -> Union[str, None]:
        messages = [message_1]
        if message_1.reply_to_message:
            messages.append(message_1.reply_to_message)
        for message in messages:
            if message.entities:
                for entity in message.entities:
                    if entity.type == MessageEntityType.URL:
                        text = message.text or message.caption
                        return text[entity.offset: entity.offset + entity.length]
            elif message.caption_entities:
                for entity in message.caption_entities:
                    if entity.type == MessageEntityType.TEXT_LINK:
                        return entity.url
        return None

    async def details(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]
        # ── 1. YouTube Data API v3 ─────────────────────────────────────────────
        api_results = await _yt_api_search(link, max_results=1)
        if api_results:
            r = api_results[0]
            duration_min = r["duration_min"]
            duration_sec = int(time_to_seconds(duration_min)) if duration_min else 0
            return r["title"], duration_min, duration_sec, r["thumb"], r["vidid"]
        # ── 2. Fallback: youtube-search-python ────────────────────────────────
        try:
            results = VideosSearch(link, limit=1)
            result_list = (await results.next()).get("result") or []
            if result_list:
                result = result_list[0]
                title = result["title"]
                duration_min = result["duration"]
                thumbnail = result["thumbnails"][0]["url"].split("?")[0]
                vidid = result["id"]
                duration_sec = int(time_to_seconds(duration_min)) if duration_min else 0
                return title, duration_min, duration_sec, thumbnail, vidid
        except Exception as exc:
            _LOGGER.warning(f"[YouTube details] search fallback failed for '{link}': {exc}")

        fallback = await _oembed_track(link)
        if fallback:
            return (
                fallback["title"],
                fallback["duration_min"],
                0,
                fallback["thumb"],
                fallback["vidid"],
            )
        raise ValueError(f"No track details found for: {link}")

    async def title(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]
        api_results = await _yt_api_search(link, max_results=1)
        if api_results:
            return api_results[0]["title"]
        results = VideosSearch(link, limit=1)
        for result in (await results.next())["result"]:
            return result["title"]

    async def duration(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]
        api_results = await _yt_api_search(link, max_results=1)
        if api_results:
            return api_results[0]["duration_min"]
        results = VideosSearch(link, limit=1)
        for result in (await results.next())["result"]:
            return result["duration"]

    async def thumbnail(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]
        api_results = await _yt_api_search(link, max_results=1)
        if api_results:
            return api_results[0]["thumb"]
        results = VideosSearch(link, limit=1)
        for result in (await results.next())["result"]:
            return result["thumbnails"][0]["url"].split("?")[0]

    async def video(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]
        try:
            downloaded_file = await download_video(link)
            if downloaded_file:
                return 1, downloaded_file
            return 0, "Video download failed"
        except Exception as e:
            return 0, f"Video download error: {e}"

    async def playlist(self, link, limit, user_id, videoid: Union[bool, str] = None):
        if videoid:
            link = self.listbase + link
        if "&" in link:
            link = link.split("&")[0]
        try:
            plist = await Playlist.get(link)
        except Exception:
            return []
        videos = plist.get("videos") or []
        ids = []
        for data in videos[:limit]:
            if not data:
                continue
            vid = data.get("id")
            if not vid:
                continue
            ids.append(vid)
        return ids

    async def related_track(self, vidid: str, played_ids: set = None, title: str = None):
        """Fetch a related YouTube track using YouTube Data API v3 + VideosSearch + Radio Mix.
        Skips vidids in `played_ids` to prevent autoplay repeats.
        Returns (details_dict, vidid) or (None, None) on failure."""

        _played = set(played_ids or set())
        _played.add(vidid)

        # Resolve title if not supplied
        base_title = (title or "").strip()
        if not base_title:
            base_title = await _resolve_track_title(vidid)

        # Clean up noisy tokens from title to build a great related-song query
        search_queries = []
        if base_title:
            clean = re.sub(r"[\(\[\{].*?[\)\]\}]", " ", base_title)
            clean = re.sub(
                r"(?i)\b(official|video|audio|lyrics|lyric|full\s*song|hd|4k|hq|music\s*video|remix|lofi|slowed|reverb)\b",
                " ",
                clean,
            )
            clean = re.sub(r"\s+", " ", clean).strip()
            if clean:
                search_queries.append(f"{clean} song")
                # Also add artist/first-words query for variety
                words = clean.split()
                if len(words) >= 2:
                    search_queries.append(f"{' '.join(words[:3])} hit songs")
        search_queries.append("latest bollywood hindi hit songs")

        # ── 1. Fast & reliable: YouTube Data API v3 ───────────────────────────
        for q in search_queries:
            try:
                api_results = await _yt_api_search(q, max_results=12)
                for r in api_results:
                    eid = r.get("vidid") or ""
                    etitle = r.get("title") or ""
                    if not eid or eid in _played or not etitle:
                        continue
                    return {
                        "title": etitle,
                        "duration_min": r.get("duration_min") or "3:45",
                        "vidid": eid,
                        "link": r.get("link") or f"https://www.youtube.com/watch?v={eid}",
                        "thumb": r.get("thumb") or f"https://i.ytimg.com/vi/{eid}/hqdefault.jpg",
                    }, eid
            except Exception as e:
                _LOGGER.warning(f"[related_track] YouTube Data API search failed for '{q}': {e}")

        # ── 2. Fallback: py_yt VideosSearch (no cookies/IP block issues) ──────
        for q in search_queries:
            try:
                results = VideosSearch(q, limit=12)
                res_list = (await results.next()).get("result") or []
                for r in res_list:
                    eid = r.get("id") or ""
                    etitle = r.get("title") or ""
                    edur = r.get("duration") or "3:45"
                    if not eid or eid in _played or not etitle:
                        continue
                    thumb = f"https://i.ytimg.com/vi/{eid}/hqdefault.jpg"
                    thumbnails = r.get("thumbnails") or []
                    if thumbnails and isinstance(thumbnails, list):
                        thumb = thumbnails[-1].get("url", thumb).split("?")[0]
                    return {
                        "title": etitle,
                        "duration_min": edur,
                        "vidid": eid,
                        "link": r.get("link") or f"https://www.youtube.com/watch?v={eid}",
                        "thumb": thumb,
                    }, eid
            except Exception as e:
                _LOGGER.warning(f"[related_track] VideosSearch failed for '{q}': {e}")

        # ── 3. Final fallback: yt-dlp Radio Mix ───────────────────────────────
        def _fetch():
            ydl_opts = _base_ydl_opts(
                extract_flat=True,
                playlist_items="2-30",
            )
            url = f"https://www.youtube.com/watch?v={vidid}&list=RD{vidid}"
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(url, download=False)
                    entries = info.get("entries") or []
                    for entry in entries:
                        eid = entry.get("id") or ""
                        etitle = entry.get("title") or ""
                        edur = entry.get("duration")
                        if (
                            not eid
                            or eid in _played
                            or not etitle
                            or etitle in ("[Private video]", "[Deleted video]")
                            or (edur and int(edur) < 60)
                        ):
                            continue
                        dur_min = "3:45"
                        if edur:
                            m, s = divmod(int(edur), 60)
                            dur_min = f"{m}:{s:02d}"
                        return {
                            "title": etitle,
                            "duration_min": dur_min,
                            "vidid": eid,
                            "link": f"https://www.youtube.com/watch?v={eid}",
                            "thumb": f"https://i.ytimg.com/vi/{eid}/hqdefault.jpg",
                        }, eid
            except Exception as e:
                _LOGGER.warning(f"[related_track] Radio Mix fetch failed for {vidid}: {e}")
            return None, None

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _fetch)

    async def track(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]

        # ── 1. YouTube Data API v3 (fastest, most reliable) ───────────────────
        api_results = await _yt_api_search(link, max_results=1)
        if api_results:
            r = api_results[0]
            return r, r["vidid"]

        # ── 2. Fallback: youtube-search-python ────────────────────────────────
        try:
            results = VideosSearch(link, limit=1)
            result_list = (await results.next()).get("result") or []
            if result_list:
                r = result_list[0]
                track_details = {
                    "title": r["title"],
                    "link": r["link"],
                    "vidid": r["id"],
                    "duration_min": r["duration"],
                    "thumb": r["thumbnails"][0]["url"].split("?")[0],
                }
                return track_details, r["id"]
        except Exception:
            pass

        # Direct links can still be resolved through oEmbed when search extraction
        # is temporarily blocked by YouTube.
        fallback = await _oembed_track(link)
        if fallback:
            return fallback, fallback["vidid"]

        # ── 3. Last resort: yt-dlp ytsearch ──────────────────────────────────
        def _ytdlp_search():
            opts = _base_ydl_opts(skip_download=True, noplaylist=True)
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(f"ytsearch1:{link}", download=False)
                if info and info.get("entries"):
                    entry = info["entries"][0]
                    dur = int(entry.get("duration") or 0)
                    m, s = divmod(dur, 60)
                    return {
                        "title": entry.get("title", "Unknown"),
                        "link": f"https://www.youtube.com/watch?v={entry['id']}",
                        "vidid": entry["id"],
                        "duration_min": f"{m}:{s:02d}",
                        "thumb": f"https://i.ytimg.com/vi/{entry['id']}/hqdefault.jpg",
                    }, entry["id"]
            return None, None

        loop = asyncio.get_event_loop()
        try:
            track_details, vidid = await loop.run_in_executor(None, _ytdlp_search)
        except Exception as exc:
            _LOGGER.warning(f"[YouTube track] yt-dlp search failed for '{link}': {exc}")
            track_details, vidid = None, None
        if track_details:
            return track_details, vidid

        raise ValueError(f"No search results found for: {link}")

    async def formats(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]
        ytdl_opts = _base_ydl_opts()
        ydl = yt_dlp.YoutubeDL(ytdl_opts)
        with ydl:
            formats_available = []
            r = ydl.extract_info(link, download=False)
            for format in r["formats"]:
                try:
                    if "dash" not in str(format["format"]).lower():
                        formats_available.append(
                            {
                                "format": format["format"],
                                "filesize": format.get("filesize"),
                                "format_id": format["format_id"],
                                "ext": format["ext"],
                                "format_note": format["format_note"],
                                "yturl": link,
                            }
                        )
                except Exception:
                    continue
        return formats_available, link

    async def slider(self, link: str, query_type: int, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]

        # ── 1. YouTube Data API v3 ────────────────────────────────────────────
        api_results = await _yt_api_search(link, max_results=10)
        if api_results and query_type < len(api_results):
            r = api_results[query_type]
            return r["title"], r["duration_min"], r["thumb"], r["vidid"]

        # ── 2. Fallback: youtube-search-python ────────────────────────────────
        try:
            a = VideosSearch(link, limit=10)
            result = (await a.next()).get("result") or []
            if result and query_type < len(result):
                r = result[query_type]
                return r["title"], r["duration"], r["thumbnails"][0]["url"].split("?")[0], r["id"]
        except Exception:
            pass

        # ── 3. Last resort: yt-dlp ytsearch10 ────────────────────────────────
        def _ytdlp_slider():
            opts = _base_ydl_opts(skip_download=True, noplaylist=True)
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(f"ytsearch10:{link}", download=False)
                if info and info.get("entries"):
                    idx = min(query_type, len(info["entries"]) - 1)
                    entry = info["entries"][idx]
                    dur = int(entry.get("duration") or 0)
                    m, s = divmod(dur, 60)
                    return (
                        entry.get("title", "Unknown"),
                        f"{m}:{s:02d}",
                        f"https://i.ytimg.com/vi/{entry['id']}/hqdefault.jpg",
                        entry["id"],
                    )
            return None, None, None, None

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _ytdlp_slider)

    async def download(
        self,
        link: str,
        mystic,
        video: Union[bool, str] = None,
        videoid: Union[bool, str] = None,
        songaudio: Union[bool, str] = None,
        songvideo: Union[bool, str] = None,
        format_id: Union[bool, str] = None,
        title: Union[bool, str] = None,
    ) -> str:
        if videoid:
            link = self.base + link
        try:
            th = title if isinstance(title, str) else None
            if video:
                downloaded_file = await download_video(link, title_hint=th)
            else:
                downloaded_file = await download_song(link, title_hint=th)
            if downloaded_file:
                return downloaded_file, True
            return None, False
        except Exception:
            return None, False


YouTube = YouTubeAPI()
