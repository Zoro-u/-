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
import os
from datetime import datetime, timedelta
from typing import Union
from ntgcalls import ConnectionNotFound, TelegramServerError
from pyrogram import Client
from pyrogram.raw.types import UpdateGroupCall
from pyrogram.types import InlineKeyboardMarkup
from pytgcalls import PyTgCalls, exceptions, types
from pytgcalls.pytgcalls_session import PyTgCallsSession
import config
from SHUKLAMUSIC import LOGGER, YouTube, app, userbot

# Patch Kurigram / modern Pyrogram UpdateGroupCall which uses `peer` instead of `chat_id`
if not hasattr(UpdateGroupCall, "chat_id"):
    def _ugc_chat_id(self):
        peer = getattr(self, "peer", None)
        if peer is None:
            return None
        return (
            getattr(peer, "channel_id", None)
            or getattr(peer, "chat_id", None)
            or getattr(peer, "user_id", None)
        )
    UpdateGroupCall.chat_id = property(_ugc_chat_id)
from SHUKLAMUSIC.misc import db
from SHUKLAMUSIC.utils.database import (
    add_active_chat,
    add_active_video_chat,
    add_autoplay_history,
    get_autoplay,
    get_autoplay_history,
    get_autoplay_titles,
    get_lang,
    get_loop,
    group_assistant,
    is_autoend,
    music_on,
    remove_active_chat,
    remove_active_video_chat,
    set_loop,
)
from SHUKLAMUSIC.utils.exceptions import AssistantErr
from SHUKLAMUSIC.utils.formatters import check_duration, seconds_to_min, speed_converter
from SHUKLAMUSIC.utils.inline.play import stream_markup, stream_markup_timer
from SHUKLAMUSIC.utils.stream.autoclear import auto_clean
from SHUKLAMUSIC.utils.thumbnails import get_thumb as gen_thumb
from SHUKLAMUSIC.utils.stream.history import push_history
from strings import get_string

autoend = {}
counter = {}
call_ready = asyncio.Event()

async def _clear_(chat_id: int):
    db[chat_id] = []
    await remove_active_video_chat(chat_id)
    await remove_active_chat(chat_id)

class Call(PyTgCalls):
    def __init__(self):
        PyTgCallsSession.notice_displayed = True

        self.userbot1 = userbot.one
        self.one = PyTgCalls(self.userbot1, cache_duration=100)

        self.userbot2 = userbot.two
        self.two = PyTgCalls(self.userbot2, cache_duration=100)

        self.userbot3 = userbot.three
        self.three = PyTgCalls(self.userbot3, cache_duration=100)

        self.userbot4 = userbot.four
        self.four = PyTgCalls(self.userbot4, cache_duration=100)

        self.userbot5 = userbot.five
        self.five = PyTgCalls(self.userbot5, cache_duration=100)

        self.userbot6 = userbot.six
        self.six = PyTgCalls(self.userbot6, cache_duration=100)

        self.userbot7 = userbot.seven
        self.seven = PyTgCalls(self.userbot7, cache_duration=100)

    def _build_stream(
        self,
        source: str,
        video: bool,
        ffmpeg: str | None = None,
        quality: str = "fhd",
    ) -> types.MediaStream:
        """Build a MediaStream.

        ``quality`` lets callers walk down a fallback ladder:
        ``fhd`` -> ``hd`` -> ``audio``.  A wrong/unsupported video quality
        makes ntgcalls reject the whole stream, which used to surface as
        "Playback Error" even though the media file itself was perfectly
        fine.  Retrying with a lower quality (and finally audio-only) keeps
        the song playing instead of failing outright.
        """
        use_video = bool(video and quality != "audio")
        if quality == "audio":
            video_quality = getattr(types.VideoQuality, "HD_720p", None)
            video_flags = types.MediaStream.Flags.IGNORE
        elif quality == "hd":
            video_quality = getattr(
                types.VideoQuality,
                "HD_720p",
                getattr(types.VideoQuality, "HD_1080p", None),
            )
            video_flags = (
                types.MediaStream.Flags.AUTO_DETECT
                if use_video
                else types.MediaStream.Flags.IGNORE
            )
        else:  # "fhd"
            video_quality = getattr(
                types.VideoQuality,
                "FHD_1080p",
                getattr(types.VideoQuality, "HD_1080p", types.VideoQuality.HD_720p),
            )
            video_flags = (
                types.MediaStream.Flags.AUTO_DETECT
                if use_video
                else types.MediaStream.Flags.IGNORE
            )

        audio_quality = getattr(types.AudioQuality, "HIGH", None)
        kwargs = dict(
            media_path=source,
            audio_flags=types.MediaStream.Flags.REQUIRED,
            video_flags=video_flags,
            ffmpeg_parameters=ffmpeg,
        )
        if audio_quality is not None:
            kwargs["audio_parameters"] = audio_quality
        if video_quality is not None:
            kwargs["video_parameters"] = video_quality
        ms = types.MediaStream(**kwargs)
        # py-tgcalls 2.2.0 stores `_media_path` internally rather than `media_path`
        ms.media_path = source
        ms._video_enabled = use_video
        return ms

    @staticmethod
    def _validate_source(source: str) -> None:
        """Fail fast (with a readable reason) if the media is unusable."""
        if not source:
            raise AssistantErr("Media source is empty — download failed.")
        # URLs / stream keys are not local files; nothing to check.
        if "://" in source or source.startswith(("http", "rtmp", "rtsp")):
            return
        if not os.path.exists(source):
            raise AssistantErr(
                f"Media file missing on disk: {os.path.basename(source)} — "
                "please retry the download."
            )
        try:
            if os.path.getsize(source) < 1024:
                raise AssistantErr(
                    f"Media file is empty/corrupt: {os.path.basename(source)}"
                )
        except OSError:
            pass

    async def _play_on_assistant(
        self,
        client: PyTgCalls,
        chat_id: int,
        stream: types.MediaStream,
    ):
        src = (
            getattr(stream, "media_path", None)
            or getattr(stream, "_media_path", None)
            or getattr(stream, "_audio_path", None)
        )
        self._validate_source(src)
        try:
            await client.play(
                chat_id=chat_id,
                stream=stream,
                config=types.GroupCallConfig(auto_start=True),
            )
            try:
                resolved_chat_id = await client.resolve_chat_id(chat_id)
                has_video = bool(
                    getattr(stream, "_video_enabled", False)
                    or getattr(stream, "camera", None) is not None
                )
                await client._app.set_call_status(
                    resolved_chat_id,
                    False,
                    False if has_video else None,
                    not has_video,
                    None,
                    client._cache_user_peer.get(resolved_chat_id),
                )
            except Exception:
                pass
        except (exceptions.NoActiveGroupCall, exceptions.NoAudioSourceFound):
            raise
        except (ConnectionNotFound, TelegramServerError):
            raise
        except Exception:
            LOGGER(__name__).exception(
                f"[play] stream rejected for chat {chat_id} "
                f"(source={src or '?'})"
            )
            raise

    async def _play_with_fallback(
        self,
        client: PyTgCalls,
        chat_id: int,
        source: str,
        video: bool,
        ffmpeg: str | None = None,
    ) -> bool:
        """Play ``source`` walking down FHD -> HD -> audio until something works.

        Used by ``change_stream`` (next song / autoplay) so a rejected video
        quality degrades to audio instead of silently killing the queue.
        """
        if video:
            ladder = [("fhd", True), ("hd", True), ("audio", False)]
        else:
            ladder = [("audio", False)]
        for quality, video_flag in ladder:
            for attempt in (1, 2):
                stream = self._build_stream(
                    source, video=video_flag, quality=quality, ffmpeg=ffmpeg
                )
                try:
                    await self._play_on_assistant(client, chat_id, stream)
                    return True
                except exceptions.NoActiveGroupCall:
                    raise
                except Exception as e:
                    LOGGER(__name__).warning(
                        f"[play_with_fallback] {type(e).__name__} "
                        f"(quality={quality}, attempt {attempt}/2) "
                        f"chat={chat_id}: {e}"
                    )
                    try:
                        await client.leave_call(chat_id, close=False)
                    except Exception:
                        pass
                    if attempt < 2:
                        await asyncio.sleep(attempt)
        return False

    async def restart_assistant(self, chat_id: int) -> bool:
        """Force-restart the PyTgCalls session used for this chat.

        ``/reboot`` used to only clear the queue and stop the stream, so a
        broken ntgcalls connection stayed broken and the very next ``/play``
        failed again with the same "Playback Error".  This actually tears the
        client down and brings it back up so playback recovers.
        """
        try:
            assistant = await group_assistant(self, chat_id)
        except Exception as e:
            LOGGER(__name__).warning(f"[reboot] no assistant for {chat_id}: {e}")
            return False

        try:
            await assistant.leave_call(chat_id, close=False)
        except Exception:
            pass

        # Stop the session if the installed py-tgcalls exposes stop().
        try:
            if hasattr(assistant, "stop"):
                await assistant.stop()
        except Exception as e:
            LOGGER(__name__).debug(f"[reboot] stop() skipped: {e}")

        await asyncio.sleep(1)

        try:
            if hasattr(assistant, "start"):
                await assistant.start()
            LOGGER(__name__).info(
                f"[reboot] PyTgCalls session restarted for chat {chat_id}"
            )
            return True
        except Exception as e:
            LOGGER(__name__).warning(
                f"[reboot] session restart failed for chat {chat_id}: {e}"
            )
            return False

    async def pause_stream(self, chat_id: int):
        assistant = await group_assistant(self, chat_id)
        await assistant.pause(chat_id)

    async def resume_stream(self, chat_id: int):
        assistant = await group_assistant(self, chat_id)
        await assistant.resume(chat_id)

    async def stop_stream(self, chat_id: int):
        assistant = await group_assistant(self, chat_id)
        try:
            await _clear_(chat_id)
            await assistant.leave_call(chat_id, close=False)
        except Exception:
            pass
        # Stop VC participant notifications
        try:
            from SHUKLAMUSIC.plugins.tools.vclogger import stop_vc_monitoring
            await stop_vc_monitoring(chat_id)
        except Exception:
            pass

    async def stop_stream_force(self, chat_id: int):
        for string, client in [
            (config.STRING1, self.one),
            (config.STRING2, self.two),
            (config.STRING3, self.three),
            (config.STRING4, self.four),
            (config.STRING5, self.five),
            (config.STRING6, self.six),
            (config.STRING7, self.seven),
        ]:
            if not string:
                continue
            try:
                await client.leave_call(chat_id, close=False)
            except Exception:
                pass
        try:
            await _clear_(chat_id)
        except Exception:
            pass

    async def speedup_stream(self, chat_id: int, file_path, speed, playing):
        assistant = await group_assistant(self, chat_id)
        if str(speed) != "1.0":
            base = os.path.basename(file_path)
            chatdir = os.path.join(os.getcwd(), "playback", str(speed))
            if not os.path.isdir(chatdir):
                os.makedirs(chatdir)
            out = os.path.join(chatdir, base)
            if not os.path.isfile(out):
                if str(speed) == "0.5":
                    vs = 2.0
                elif str(speed) == "0.75":
                    vs = 1.35
                elif str(speed) == "1.5":
                    vs = 0.68
                elif str(speed) == "2.0":
                    vs = 0.5
                else:
                    vs = 1.0
                proc = await asyncio.create_subprocess_shell(
                    cmd=(
                        "ffmpeg "
                        "-i "
                        f"{file_path} "
                        "-filter:v "
                        f"setpts={vs}*PTS "
                        "-filter:a "
                        f"atempo={speed} "
                        f"{out}"
                    ),
                    stdin=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                await proc.communicate()
        else:
            out = file_path
        dur = await asyncio.get_event_loop().run_in_executor(None, check_duration, out)
        dur = int(dur)
        played, con_seconds = speed_converter(playing[0]["played"], speed)
        duration = seconds_to_min(dur)
        xx = f"-ss {played} -to {duration}"
        video_mode = playing[0]["streamtype"] == "video"
        stream = self._build_stream(out, video=video_mode, ffmpeg=xx)
        if str(db[chat_id][0]["file"]) == str(file_path):
            await self._play_on_assistant(assistant, chat_id, stream)
        else:
            raise AssistantErr("Umm")
        if str(db[chat_id][0]["file"]) == str(file_path):
            exis = (playing[0]).get("old_dur")
            if not exis:
                db[chat_id][0]["old_dur"] = db[chat_id][0]["dur"]
                db[chat_id][0]["old_second"] = db[chat_id][0]["seconds"]
            db[chat_id][0]["played"] = con_seconds
            db[chat_id][0]["dur"] = duration
            db[chat_id][0]["seconds"] = dur
            db[chat_id][0]["speed_path"] = out
            db[chat_id][0]["speed"] = speed

    async def force_stop_stream(self, chat_id: int):
        assistant = await group_assistant(self, chat_id)
        try:
            check = db.get(chat_id)
            check.pop(0)
        except Exception:
            pass
        await remove_active_video_chat(chat_id)
        await remove_active_chat(chat_id)
        try:
            await assistant.leave_call(chat_id, close=False)
        except Exception:
            pass

    async def skip_stream(
        self,
        chat_id: int,
        link: str,
        video: Union[bool, str] = None,
        image: Union[bool, str] = None,
    ):
        assistant = await group_assistant(self, chat_id)
        if not await self._play_with_fallback(
            assistant, chat_id, link, bool(video)
        ):
            raise AssistantErr("Could not start the next track on any quality.")

    async def seek_stream(self, chat_id, file_path, to_seek, duration, mode):
        assistant = await group_assistant(self, chat_id)
        ffmpeg = f"-ss {to_seek} -to {duration}"
        video_mode = mode == "video"
        if not await self._play_with_fallback(
            assistant, chat_id, file_path, video_mode, ffmpeg=ffmpeg
        ):
            raise AssistantErr("Could not seek the current track.")

    async def stream_call(self, link):
        assistant = await group_assistant(self, config.LOG_GROUP_ID)
        stream = self._build_stream(link, video=True)
        await self._play_on_assistant(assistant, config.LOG_GROUP_ID, stream)
        await asyncio.sleep(0.2)
        try:
            await assistant.leave_call(config.LOG_GROUP_ID, close=False)
        except Exception:
            pass

    async def join_call(
        self,
        chat_id: int,
        original_chat_id: int,
        link,
        video: Union[bool, str] = None,
        image: Union[bool, str] = None,
    ):
        assistant = await group_assistant(self, chat_id)
        language = await get_lang(chat_id)
        _ = get_string(language)

        # ── Fallback ladder ────────────────────────────────────────────────
        # If 1080p video is rejected by ntgcalls/Telegram we still want the
        # song to play, so we walk down: FHD video -> HD video -> audio only.
        if video:
            ladder = [("fhd", True), ("hd", True), ("audio", False)]
        else:
            ladder = [("audio", False)]

        last_exc = None
        played = False
        played_video = False
        # Validate the media once, before burning retries on it.
        self._validate_source(link)
        for quality, video_flag in ladder:
            for attempt in range(1, 3):  # 2 attempts per quality level
                stream = self._build_stream(
                    link, video=video_flag, quality=quality
                )
                try:
                    await self._play_on_assistant(assistant, chat_id, stream)
                    played = True
                    played_video = video_flag
                    break
                except exceptions.NoActiveGroupCall:
                    raise AssistantErr(_["call_8"])
                except exceptions.NoAudioSourceFound:
                    last_exc = "no_audio_source"
                    LOGGER(__name__).warning(
                        f"[join_call] NoAudioSourceFound for chat {chat_id} "
                        f"(quality={quality}, attempt {attempt}/2)"
                    )
                    break  # try next quality level
                except (ConnectionNotFound, TelegramServerError) as e:
                    last_exc = e
                    LOGGER(__name__).warning(
                        f"[join_call] {type(e).__name__} for chat {chat_id} "
                        f"(quality={quality}, attempt {attempt}/2): {e}"
                    )
                    try:
                        await assistant.leave_call(chat_id, close=False)
                    except Exception:
                        pass
                    if attempt < 2:
                        await asyncio.sleep(attempt * 2)
                except Exception as e:
                    last_exc = e
                    LOGGER(__name__).exception(
                        f"[join_call] {type(e).__name__} for chat {chat_id} "
                        f"(quality={quality}, attempt {attempt}/2): {e}"
                    )
                    try:
                        await assistant.leave_call(chat_id, close=False)
                    except Exception:
                        pass
                    try:
                        if hasattr(assistant, "_app") and assistant._app:
                            await assistant._app.get_chat(chat_id)
                    except Exception:
                        pass
                    if attempt < 2:
                        await asyncio.sleep(attempt * 2)
            if played:
                if quality != ("fhd" if video else "audio"):
                    LOGGER(__name__).info(
                        f"[join_call] chat {chat_id}: fell back to '{quality}' "
                        f"(video={video_flag}) after a higher quality failed."
                    )
                break
            await asyncio.sleep(1)

        if not played:
            if last_exc == "no_audio_source":
                raise AssistantErr(_["call_11"])
            if isinstance(last_exc, (ConnectionNotFound, TelegramServerError)):
                raise AssistantErr(_["call_10"])
            raise AssistantErr(_["call_12"])
        await add_active_chat(chat_id)
        await music_on(chat_id)
        if played_video:
            await add_active_video_chat(chat_id)
        # Start VC participant notifications
        try:
            from SHUKLAMUSIC.plugins.tools.vclogger import start_vc_monitoring
            asyncio.create_task(start_vc_monitoring(chat_id))
        except Exception:
            pass
        autoend.pop(chat_id, None)
        counter.pop(chat_id, None)

    async def _autoplay_play(self, client: PyTgCalls, chat_id: int, popped: dict) -> bool:
        """Find + download + start one related track. Returns True on success."""
        try:
            last_title = popped.get("title", "")
            last_vidid = popped.get("vidid", "")
            original_chat_id = popped.get("chat_id", chat_id)
            language_ap = await get_lang(chat_id)
            _ap = get_string(language_ap)
            played_ids = await get_autoplay_history(chat_id)
            played_titles = await get_autoplay_titles(chat_id)

            details, new_vidid = await YouTube.related_track(
                last_vidid,
                played_ids=played_ids,
                title=last_title,
                played_titles=played_titles,
            )
            if not details or not new_vidid:
                return False
            if new_vidid == last_vidid or new_vidid in played_ids:
                return False

            from SHUKLAMUSIC.utils.stream.queue import put_queue

            # Inherit video/audio mode from the song that just ended
            autoplay_video = popped.get("streamtype", "audio") == "video"
            file_path, direct = await YouTube.download(
                new_vidid,
                None,
                videoid=True,
                video=autoplay_video,
                title=details.get("title"),
            )
            if not file_path:
                LOGGER(__name__).warning(f"[autoplay] download failed for {new_vidid}")
                return False

            # Record history only after a successful download
            await add_autoplay_history(chat_id, last_vidid, last_title)
            await add_autoplay_history(chat_id, new_vidid, details.get("title"))

            db[chat_id] = []
            if not await self._play_with_fallback(
                client, chat_id, file_path, autoplay_video
            ):
                LOGGER(__name__).warning(
                    f"[autoplay] could not start {new_vidid} on any quality"
                )
                return False
            await music_on(chat_id)
            await put_queue(
                chat_id,
                original_chat_id,
                file_path if direct else f"vid_{new_vidid}",
                details["title"],
                details["duration_min"],
                "\u2764\ufe0f\u200d\ud83d\udd25 \u1d00\u1d1c\u1d1b\u1d0f\u1d18\u029f\u1d00\u028f",
                new_vidid,
                0,
                "video" if autoplay_video else "audio",
            )
            img = await gen_thumb(new_vidid)
            ap_button = stream_markup_timer(
                _ap, chat_id, "0:00", details["duration_min"],
                videoid=new_vidid, autoplay=True,
            )
            ap_title = details["title"].title()
            run = await app.send_photo(
                original_chat_id,
                photo=img,
                has_spoiler=True,
                caption=_ap["stream_1"].format(
                    f"https://t.me/{app.username}?start=info_{new_vidid}",
                    ap_title[:23],
                    details["duration_min"],
                    "\u2764\ufe0f\u200d\ud83d\udd25 \u1d00\u1d1c\u1d1b\u1d0f\u1d18\u029f\u1d00\u028f",
                ),
                reply_markup=InlineKeyboardMarkup(ap_button),
            )
            if db.get(chat_id) and len(db[chat_id]) > 0:
                db[chat_id][0]["mystic"] = run
                db[chat_id][0]["markup"] = "stream"
                try:
                    push_history(chat_id, dict(db[chat_id][0]))
                except Exception:
                    pass
            LOGGER(__name__).info(f"[autoplay] now playing '{ap_title}' in chat {chat_id}")
            return True
        except Exception as _ap_err:
            LOGGER(__name__).warning(f"[autoplay] failed for chat {chat_id}: {_ap_err}")
            return False

    async def _autoplay_retry(self, client: PyTgCalls, chat_id: int, popped: dict):
        """Keep trying to find the next song while staying in the voice chat."""
        try:
            from SHUKLAMUSIC.utils.database import is_active_chat
        except Exception:
            is_active_chat = None
        for attempt in range(1, 41):   # ~10 minutes of retries
            await asyncio.sleep(15)
            try:
                if not await get_autoplay(chat_id):
                    # Autoplay turned off and queue is empty → normal leave.
                    if not db.get(chat_id):
                        await _clear_(chat_id)
                        await client.leave_call(chat_id, close=False)
                    return
                if is_active_chat is not None and not await is_active_chat(chat_id):
                    return
                if db.get(chat_id):
                    return  # user queued something manually
                if await self._autoplay_play(client, chat_id, popped):
                    return
                LOGGER(__name__).info(
                    f"[autoplay] retry {attempt}/40 for chat {chat_id} failed; staying in VC"
                )
            except Exception as exc:
                LOGGER(__name__).warning(f"[autoplay] retry loop error for {chat_id}: {exc}")
        LOGGER(__name__).warning(
            f"[autoplay] gave up finding a track for chat {chat_id}, but staying in VC"
        )

    async def change_stream(self, client: PyTgCalls, chat_id: int):
        check = db.get(chat_id)
        popped = None
        loop = await get_loop(chat_id)
        if not check:
            # Nothing queued — never leave just because of a stray event.
            return
        try:
            # Guard against premature StreamEnded at track startup (first 10s).
            if check and len(check) > 0 and loop == 0:
                cur = check[0]
                played_sec = int(cur.get("played", 0))
                total_sec = int(cur.get("seconds", 0))
                cur_file = str(cur.get("file", ""))
                if (
                    total_sec > 30
                    and played_sec < 10
                    and not cur.get("_recovered")
                    and cur_file
                    and os.path.exists(cur_file)
                ):
                    cur["_recovered"] = True
                    video_mode = str(cur.get("streamtype", "")) == "video"
                    seek_arg = f"-ss {max(0, played_sec)}" if played_sec > 1 else None
                    if await self._play_with_fallback(
                        client, chat_id, cur_file, video_mode, ffmpeg=seek_arg
                    ):
                        LOGGER(__name__).info(
                            f"[change_stream] Recovered early StreamEnded at "
                            f"{played_sec}s/{total_sec}s for chat {chat_id}"
                        )
                        return
            if loop == 0:
                popped = check.pop(0)
            else:
                loop = loop - 1
                await set_loop(chat_id, loop)
            await auto_clean(popped)
            if not check:
                # ── Autoplay: queue a related track instead of leaving ──
                if await get_autoplay(chat_id) and popped:
                    if await self._autoplay_play(client, chat_id, popped):
                        return
                    LOGGER(__name__).warning(
                        f"[autoplay] no track found for chat {chat_id}; "
                        f"staying in VC and retrying in background"
                    )
                    asyncio.create_task(self._autoplay_retry(client, chat_id, popped))
                    return
                await _clear_(chat_id)
                return await client.leave_call(chat_id, close=False)
        except Exception as _cs_err:
            LOGGER(__name__).warning(f"[change_stream] error for chat {chat_id}: {_cs_err}")
            try:
                if await get_autoplay(chat_id):
                    return
            except Exception:
                pass
            try:
                await _clear_(chat_id)
                return await client.leave_call(chat_id, close=False)
            except Exception:
                return
        queued = check[0]["file"]
        language = await get_lang(chat_id)
        _ = get_string(language)
        title = (check[0]["title"]).title()
        user = check[0]["by"]
        original_chat_id = check[0]["chat_id"]
        streamtype = check[0]["streamtype"]
        videoid = check[0]["vidid"]
        db[chat_id][0]["played"] = 0
        exis = (check[0]).get("old_dur")
        if exis:
            db[chat_id][0]["dur"] = exis
            db[chat_id][0]["seconds"] = check[0]["old_second"]
            db[chat_id][0]["speed_path"] = None
            db[chat_id][0]["speed"] = 1.0
        video = True if str(streamtype) == "video" else False
        if "live_" in queued:
            n, link = await YouTube.video(videoid, True)
            if n == 0:
                return await app.send_message(
                    original_chat_id,
                    text=_["call_6"],
                )
            if not await self._play_with_fallback(client, chat_id, link, video):
                return await app.send_message(
                    original_chat_id,
                    text=_["call_6"],
                )
            img = await gen_thumb(videoid)
            button = stream_markup(_, chat_id, videoid)
            run = await app.send_photo(
                chat_id=original_chat_id,
                photo=img,
                caption=_["stream_1"].format(
                    f"https://t.me/{app.username}?start=info_{videoid}",
                    title[:23],
                    check[0]["dur"],
                    user,
                ),
                reply_markup=InlineKeyboardMarkup(button),
            )
            db[chat_id][0]["mystic"] = run
            db[chat_id][0]["markup"] = "tg"
        elif "vid_" in queued:
            mystic = await app.send_message(original_chat_id, _["call_7"])
            try:
                file_path, direct = await YouTube.download(
                    videoid,
                    mystic,
                    videoid=True,
                    video=video,
                    title=check[0].get("title"),
                )
            except Exception:
                return await mystic.edit_text(
                    _["call_6"], disable_web_page_preview=True
                )
            if not await self._play_with_fallback(
                client, chat_id, file_path, video
            ):
                return await app.send_message(
                    original_chat_id,
                    text=_["call_6"],
                )
            img = await gen_thumb(videoid)
            button = stream_markup(_, chat_id, videoid)
            await mystic.delete()
            run = await app.send_photo(
                chat_id=original_chat_id,
                photo=img,
                caption=_["stream_1"].format(
                    f"https://t.me/{app.username}?start=info_{videoid}",
                    title[:23],
                    check[0]["dur"],
                    user,
                ),
                reply_markup=InlineKeyboardMarkup(button),
            )
            db[chat_id][0]["mystic"] = run
            db[chat_id][0]["markup"] = "stream"

        elif "index_" in queued:
            if not await self._play_with_fallback(
                client, chat_id, videoid, video
            ):
                return await app.send_message(
                    original_chat_id,
                    text=_["call_6"],
                )
            button = stream_markup(_, chat_id, videoid)
            run = await app.send_photo(
                chat_id=original_chat_id,
                photo=config.STREAM_IMG_URL,
                caption=_["stream_2"].format(user),
                reply_markup=InlineKeyboardMarkup(button),
            )
            db[chat_id][0]["mystic"] = run
            db[chat_id][0]["markup"] = "tg"
        else:
            if not await self._play_with_fallback(
                client, chat_id, queued, video
            ):
                return await app.send_message(
                    original_chat_id,
                    text=_["call_6"],
                )
            if videoid == "telegram":
                button = stream_markup(_, chat_id, videoid)
                run = await app.send_photo(
                    chat_id=original_chat_id,
                    photo=(
                        config.TELEGRAM_AUDIO_URL
                        if str(streamtype) == "audio"
                        else config.TELEGRAM_VIDEO_URL
                    ),
                    caption=_["stream_1"].format(
                        config.SUPPORT_GROUP, title[:23], check[0]["dur"], user
                    ),
                    reply_markup=InlineKeyboardMarkup(button),
                )
                db[chat_id][0]["mystic"] = run
                db[chat_id][0]["markup"] = "tg"
            elif videoid == "soundcloud":
                button = stream_markup(_, chat_id, videoid)
                run = await app.send_photo(
                    chat_id=original_chat_id,
                    photo=config.SOUNCLOUD_IMG_URL,
                    caption=_["stream_1"].format(
                        config.SUPPORT_GROUP, title[:23], check[0]["dur"], user
                    ),
                    reply_markup=InlineKeyboardMarkup(button),
                )
                db[chat_id][0]["mystic"] = run
                db[chat_id][0]["markup"] = "tg"
            else:
                img = await gen_thumb(videoid)
                button = stream_markup(_, chat_id, videoid)
                run = await app.send_photo(
                    chat_id=original_chat_id,
                    photo=img,
                    caption=_["stream_1"].format(
                        f"https://t.me/{app.username}?start=info_{videoid}",
                        title[:23],
                        check[0]["dur"],
                        user,
                    ),
                    reply_markup=InlineKeyboardMarkup(button),
                )
                db[chat_id][0]["mystic"] = run
                db[chat_id][0]["markup"] = "stream"

    async def ping(self):
        from SHUKLAMUSIC.core.userbot import assistants
        clients = [
            (1, self.one),
            (2, self.two),
            (3, self.three),
            (4, self.four),
            (5, self.five),
            (6, self.six),
            (7, self.seven),
        ]
        values = []
        for idx, client in clients:
            if idx not in assistants:
                continue
            try:
                values.append(float(await client.ping))
            except Exception:
                continue
        return str(round(sum(values) / len(values), 3)) if values else "0"

    async def start(self):
        from SHUKLAMUSIC.core.userbot import assistants
        LOGGER(__name__).info("Starting PyTgCalls Client...\n")
        if self.userbot1 is not userbot.one:
            self.userbot1 = userbot.one
            self.one = PyTgCalls(self.userbot1, cache_duration=100)
        for idx, (string, client) in enumerate(
            [
                (config.STRING1, self.one),
                (config.STRING2, self.two),
                (config.STRING3, self.three),
                (config.STRING4, self.four),
                (config.STRING5, self.five),
                (config.STRING6, self.six),
                (config.STRING7, self.seven),
            ],
            start=1,
        ):
            if not string or idx not in assistants:
                continue
            try:
                await client.start()
            except Exception as ex:
                LOGGER(__name__).error(f"PyTgCalls client {idx} failed to start ({type(ex).__name__}: {ex})")
        call_ready.set()

    async def decorators(self):
        from SHUKLAMUSIC.core.userbot import assistants
        for idx, (string, client) in enumerate(
            [
                (config.STRING1, self.one),
                (config.STRING2, self.two),
                (config.STRING3, self.three),
                (config.STRING4, self.four),
                (config.STRING5, self.five),
                (config.STRING6, self.six),
                (config.STRING7, self.seven),
            ],
            start=1,
        ):
            if not string or idx not in assistants:
                continue
            @client.on_update()
            async def _update_handler(_, update: types.Update, _client=client):
                if isinstance(update, types.StreamEnded):
                    stream_type = getattr(update, "stream_type", None)
                    if stream_type in (None, types.StreamEnded.Type.AUDIO):
                        await self.change_stream(_client, update.chat_id)
                elif isinstance(update, types.ChatUpdate):
                    if update.status in [
                        types.ChatUpdate.Status.KICKED,
                        types.ChatUpdate.Status.CLOSED_VOICE_CHAT,
                    ]:
                        await self.stop_stream(update.chat_id)

SHUKLA = Call()
