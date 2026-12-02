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
import time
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
from SHUKLAMUSIC.utils.media import has_video_stream
from SHUKLAMUSIC.utils.stream.presence import chat_in_calls
from SHUKLAMUSIC.utils.stream.autoclear import auto_clean
from SHUKLAMUSIC.utils.thumbnails import get_thumb as gen_thumb
from SHUKLAMUSIC.utils.stream.history import push_history
from strings import get_string

autoend = {}
counter = {}

# ── Playback lifecycle bookkeeping ──────────────────────────────────────────
#   idle_leave_tasks : per-chat timer that leaves the VC after the queue has
#                      been empty for VC_IDLE_LEAVE_SECONDS (instead of leaving
#                      the instant the last song finishes).
#   stream_end_guard : last time a StreamEnded(AUDIO) event was honoured, used
#                      to drop duplicate events that used to skip tracks or
#                      kick the assistant out of the voice chat.
#   change_locks     : serialises change_stream() so two stream-end events can
#                      never advance the queue at the same time.
idle_leave_tasks: dict[int, asyncio.Task] = {}
stream_end_guard: dict[int, float] = {}
change_locks: dict[int, asyncio.Lock] = {}

STREAM_END_DEBOUNCE_SECONDS = 1.5
VIDEO_EXTENSIONS = (".mp4", ".mkv", ".webm", ".mov", ".m4v", ".ts", ".flv", ".avi")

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
    ) -> types.MediaStream:
        # NOTE:
        #   For video playback we must *force* the video track (REQUIRED).
        #   AUTO_DETECT silently drops the video track on some ntgcalls builds
        #   when the container/probe is not 100% recognised, which is exactly
        #   why /vplay used to play audio only.
        # Only force the video track when the source can actually carry video.
        # Forcing REQUIRED on an audio-only file makes ntgcalls raise
        # NoVideoSourceFound, so we degrade gracefully instead.
        _src = str(source or "").lower().split("?")[0]
        _is_video_src = _src.startswith(("http://", "https://")) or _src.endswith(
            VIDEO_EXTENSIONS
        )
        if video and _is_video_src:
            video_flags = types.MediaStream.Flags.REQUIRED
        elif video:
            video_flags = types.MediaStream.Flags.IGNORE
            LOGGER(__name__).warning(
                f"[stream] video requested but source is not a video container "
                f"({source!r}) — streaming audio only"
            )
        else:
            video_flags = types.MediaStream.Flags.IGNORE
        try:
            LOGGER(__name__).info(
                "Building media stream | video=%s | flags=%s | src=%s",
                bool(video),
                video_flags,
                source,
            )
        except Exception:
            pass
        return types.MediaStream(
            media_path=source,
            audio_parameters=types.AudioQuality.HIGH,
            # 720p keeps the video pipeline light enough to stay stable on the
            # small VPS/repl instances this bot usually runs on. Upscaling every
            # track to 1080p used to stall the video track (audio kept playing
            # while Telegram showed no video at all).
            video_parameters=types.VideoQuality.HD_720p,
            audio_flags=types.MediaStream.Flags.REQUIRED,
            video_flags=video_flags,
            ffmpeg_parameters=ffmpeg,
        )

    async def _play_on_assistant(
        self,
        client: PyTgCalls,
        chat_id: int,
        stream: types.MediaStream,
    ):
        try:
            await client.play(
                chat_id=chat_id,
                stream=stream,
                config=types.GroupCallConfig(auto_start=True),
            )
        except exceptions.NoActiveGroupCall:
            raise
        except exceptions.NoAudioSourceFound:
            raise
        except (ConnectionNotFound, TelegramServerError):
            raise
        except Exception:
            raise

    # ── lifecycle helpers ───────────────────────────────────────────────────
    def _lock_for(self, chat_id: int) -> asyncio.Lock:
        lock = change_locks.get(chat_id)
        if lock is None:
            lock = asyncio.Lock()
            change_locks[chat_id] = lock
        return lock

    def _cancel_idle_leave(self, chat_id: int) -> None:
        task = idle_leave_tasks.pop(chat_id, None)
        if task is not None and not task.done():
            task.cancel()

    async def _idle_leave(self, client, chat_id: int, delay: int) -> None:
        """Leave the VC only after it stayed idle for ``delay`` seconds."""
        try:
            await asyncio.sleep(delay)
        except asyncio.CancelledError:
            return
        idle_leave_tasks.pop(chat_id, None)
        # Something started playing again while we were waiting.
        if db.get(chat_id):
            return
        try:
            if await is_active_chat(chat_id):
                return
        except Exception:
            pass
        try:
            await client.leave_call(chat_id, close=False)
            LOGGER(__name__).info(
                f"[idle] assistant left VC {chat_id} after {delay}s of silence"
            )
        except Exception as exc:
            LOGGER(__name__).warning(
                f"[idle] could not leave VC {chat_id}: {type(exc).__name__}: {exc}"
            )

    def _schedule_idle_leave(self, client, chat_id: int) -> bool:
        """Keep the assistant in the VC for a while instead of leaving at once.

        Returns True when a timer was scheduled (caller should *not* leave now).
        """
        from SHUKLAMUSIC.utils.stream.lifecycle import resolve_idle_delay

        delay = resolve_idle_delay(
            getattr(config, "VC_IDLE_LEAVE_SECONDS", 0),
            bool(getattr(config, "AUTO_LEAVE_ON_QUEUE_EMPTY", False)),
        )
        if delay <= 0:
            return False
        self._cancel_idle_leave(chat_id)
        idle_leave_tasks[chat_id] = asyncio.create_task(
            self._idle_leave(client, chat_id, delay)
        )
        LOGGER(__name__).info(
            f"[idle] queue empty in {chat_id}; assistant stays in VC for {delay}s"
        )
        return True

    async def is_connected(self, chat_id: int) -> bool:
        """True only when the assistant really has an active call for ``chat_id``.

        The database ``is_active_chat`` flag survives crashes and restarts, so
        trusting it blindly made /play and /vplay queue tracks into a call the
        assistant had already left (nothing played, no video appeared).
        """
        try:
            assistant = await group_assistant(self, chat_id)
        except Exception:
            return True  # cannot resolve an assistant: do not destroy state
        try:
            calls = await assistant.calls
        except Exception as exc:
            LOGGER(__name__).warning(
                f"[presence] could not read calls for {chat_id}: "
                f"{type(exc).__name__}: {exc}"
            )
            return True  # unknown state: keep current behaviour
        return chat_in_calls(calls, chat_id)

    async def pause_stream(self, chat_id: int):
        assistant = await group_assistant(self, chat_id)
        await assistant.pause(chat_id)

    async def resume_stream(self, chat_id: int):
        assistant = await group_assistant(self, chat_id)
        await assistant.resume(chat_id)

    async def stop_stream(self, chat_id: int):
        self._cancel_idle_leave(chat_id)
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
        self._cancel_idle_leave(chat_id)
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

    async def _leave_if_autoend_expired(self, client, chat_id: int) -> bool:
        deadline = autoend.get(chat_id)
        if (
            not isinstance(deadline, datetime)
            or datetime.now() < deadline
            or not await is_autoend()
        ):
            return False
        autoend[chat_id] = {}
        await _clear_(chat_id)
        await client.leave_call(chat_id, close=False)
        return True

    async def force_stop_stream(self, chat_id: int):
        self._cancel_idle_leave(chat_id)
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
        stream = self._build_stream(link, video=bool(video))
        await self._play_on_assistant(assistant, chat_id, stream)

    async def seek_stream(self, chat_id, file_path, to_seek, duration, mode):
        assistant = await group_assistant(self, chat_id)
        ffmpeg = f"-ss {to_seek} -to {duration}"
        video_mode = mode == "video"
        stream = self._build_stream(
            file_path,
            video=video_mode,
            ffmpeg=ffmpeg,
        )
        await self._play_on_assistant(assistant, chat_id, stream)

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
        self._cancel_idle_leave(chat_id)
        assistant = await group_assistant(self, chat_id)
        language = await get_lang(chat_id)
        _ = get_string(language)

        # ── Video sanity check ──────────────────────────────────────────────
        # A file can be named .mp4 and still contain audio only (broken
        # downloader payloads). Playing it with video_flags=REQUIRED makes
        # ntgcalls raise NoVideoSourceFound and the whole /vplay fails, so we
        # verify the track before handing it to the assistant.
        video_requested = bool(video)
        if video_requested and os.path.isfile(str(link)):
            try:
                if not await has_video_stream(str(link)):
                    LOGGER(__name__).warning(
                        f"[join_call] video requested for {chat_id} but "
                        f"{link!r} has no video track — streaming audio only"
                    )
                    video_requested = False
            except Exception as exc:
                LOGGER(__name__).warning(
                    f"[join_call] video probe failed for {link!r}: "
                    f"{type(exc).__name__}: {exc}"
                )

        stream = self._build_stream(link, video=video_requested)

        # ── Auto-retry for transient Telegram/connection errors (up to 3 tries) ──
        last_exc = None
        attempt = 0
        video_fallback_used = False
        while attempt < 3:
            attempt += 1
            try:
                await self._play_on_assistant(assistant, chat_id, stream)
                last_exc = None
                break  # success
            except exceptions.NoActiveGroupCall:
                raise AssistantErr(_["call_8"])
            except exceptions.NoAudioSourceFound:
                raise AssistantErr(_["call_11"])
            except exceptions.NoVideoSourceFound:
                # The container carried no usable video track after all.
                # Retry the very same track as audio instead of failing.
                if video_requested and not video_fallback_used:
                    video_fallback_used = True
                    video_requested = False
                    stream = self._build_stream(link, video=False)
                    attempt -= 1  # the fallback does not consume an attempt
                    LOGGER(__name__).warning(
                        f"[join_call] no video track usable for {chat_id}; "
                        "falling back to audio-only playback"
                    )
                    await asyncio.sleep(0.5)
                    continue
                raise AssistantErr(_["call_11"])
            except (ConnectionNotFound, TelegramServerError) as e:
                last_exc = e
                LOGGER(__name__).warning(
                    f"[join_call] attempt {attempt}/3 – TelegramServerError/ConnectionNotFound "
                    f"for chat {chat_id}: {e}"
                )
                if attempt < 3:
                    await asyncio.sleep(attempt * 2)   # 2s, 4s backoff
                    # rebuild stream for next attempt
                    stream = self._build_stream(link, video=video_requested)
            except Exception as e:
                last_exc = e
                LOGGER(__name__).warning(
                    f"[join_call] attempt {attempt}/3 – unexpected error "
                    f"for chat {chat_id}: {type(e).__name__}: {e}"
                )
                if attempt < 3:
                    await asyncio.sleep(attempt * 2)
                    stream = self._build_stream(link, video=video_requested)

        if last_exc is not None:
            if isinstance(last_exc, (ConnectionNotFound, TelegramServerError)):
                raise AssistantErr(_["call_10"])
            raise AssistantErr(_["call_12"])
        await add_active_chat(chat_id)
        await music_on(chat_id)
        if video_requested:
            await add_active_video_chat(chat_id)
        else:
            await remove_active_video_chat(chat_id)
        # Start VC participant notifications
        try:
            from SHUKLAMUSIC.plugins.tools.vclogger import start_vc_monitoring
            asyncio.create_task(start_vc_monitoring(chat_id))
        except Exception:
            pass
        if await is_autoend():
            counter[chat_id] = {}
            try:
                users = len(await assistant.get_participants(chat_id))
            except Exception as exc:
                LOGGER(__name__).warning(
                    f"[join_call] participant check failed for {chat_id}: "
                    f"{type(exc).__name__}: {exc}"
                )
                users = 0
            if users == 1:
                autoend[chat_id] = datetime.now() + timedelta(minutes=1)

    async def change_stream(self, client: PyTgCalls, chat_id: int):
        """Advance the queue exactly once per finished stream.

        PyTgCalls can deliver more than one ``StreamEnded`` event for the same
        track (and the video track may report its own end). Serialising the
        handler stops the queue from being advanced twice, which used to make
        the assistant skip a song and then leave the voice chat.
        """
        async with self._lock_for(chat_id):
            return await self._change_stream(client, chat_id)

    async def _change_stream(self, client: PyTgCalls, chat_id: int):
        self._cancel_idle_leave(chat_id)
        check = db.get(chat_id)
        popped = None
        loop = await get_loop(chat_id)
        try:
            if loop == 0:
                popped = check.pop(0)
            else:
                loop = loop - 1
                await set_loop(chat_id, loop)
            await auto_clean(popped)
            if await self._leave_if_autoend_expired(client, chat_id):
                return
            if not check:
                # ── Autoplay: queue a related track instead of leaving ──
                _ap_on = await get_autoplay(chat_id)
                LOGGER(__name__).info(
                    f"[autoplay] queue empty | chat={chat_id} | enabled={_ap_on} | "
                    f"popped={bool(popped)}"
                )
                if _ap_on and popped:
                    try:
                        last_title = popped.get("title", "")
                        last_vidid = popped.get("vidid", "")
                        original_chat_id = popped.get("chat_id", chat_id)
                        language_ap = await get_lang(chat_id)
                        _ap = get_string(language_ap)
                        played_ids = await get_autoplay_history(chat_id)
                        # Prefer Radio-playlist related songs; fall back to title search
                        details, new_vidid = await YouTube.related_track(last_vidid, played_ids=played_ids)
                        LOGGER(__name__).info(
                            f"[autoplay] related_track({last_vidid}) → {new_vidid!r} "
                            f"(found={bool(details)})"
                        )
                        if not details and last_title:
                            details, new_vidid = await YouTube.track(last_title)
                            LOGGER(__name__).info(
                                f"[autoplay] title fallback({last_title!r}) → {new_vidid!r} "
                                f"(found={bool(details)})"
                            )
                        if details and new_vidid and new_vidid != last_vidid and new_vidid not in played_ids:
                            from SHUKLAMUSIC.utils.stream.queue import put_queue
                            # Inherit video/audio mode from the song that just ended
                            autoplay_video = popped.get("streamtype", "audio") == "video"
                            # Download BEFORE clearing queue to avoid losing state on failure
                            file_path, direct = await YouTube.download(
                                new_vidid, None, videoid=True, video=autoplay_video
                            )
                            if not file_path:
                                raise ValueError("Autoplay download returned None")
                            if await self._leave_if_autoend_expired(client, chat_id):
                                return
                            # Record history only after successful download
                            await add_autoplay_history(chat_id, last_vidid)
                            await add_autoplay_history(chat_id, new_vidid)
                            db[chat_id] = []
                            ap_stream = self._build_stream(file_path, video=autoplay_video)
                            await self._play_on_assistant(client, chat_id, ap_stream)
                            LOGGER(__name__).info(
                                f"[autoplay] ▶ now playing {new_vidid} "
                                f"({details['title']}) in chat {chat_id} "
                                f"| mode={'video' if autoplay_video else 'audio'}"
                            )
                            await put_queue(
                                chat_id,
                                original_chat_id,
                                file_path if direct else f"vid_{new_vidid}",
                                details["title"],
                                details["duration_min"],
                                "❤️‍🔥 ᴀᴜᴛᴏᴘʟᴀʏ",
                                new_vidid,
                                0,
                                "video" if autoplay_video else "audio",
                            )
                            img = await gen_thumb(new_vidid)
                            ap_button = stream_markup_timer(_ap, chat_id, "0:00", details["duration_min"], videoid=new_vidid, autoplay=True)
                            ap_title = details["title"].title()
                            run = await app.send_photo(
                                original_chat_id,
                                photo=img,
                                has_spoiler=True,
                                caption=_ap["stream_1"].format(
                                    f"https://t.me/{app.username}?start=info_{new_vidid}",
                                    ap_title[:23],
                                    details["duration_min"],
                                    "❤️‍🔥 ᴀᴜᴛᴏᴘʟᴀʏ",
                                ),
                                reply_markup=InlineKeyboardMarkup(ap_button),
                            )
                            # Guard against race: put_queue must have populated db
                            if db.get(chat_id) and len(db[chat_id]) > 0:
                                db[chat_id][0]["mystic"] = run
                                db[chat_id][0]["markup"] = "stream"
                                # Push to history so ⏮ Back works after autoplay
                                try:
                                    push_history(chat_id, dict(db[chat_id][0]))
                                except Exception:
                                    pass
                            return
                    except Exception as _ap_err:
                        LOGGER(__name__).warning(f"[autoplay] failed for chat {chat_id}: {_ap_err}")
                        # autoplay failed → fall through and leave normally
                await _clear_(chat_id)
                # Stay in the voice chat for a while instead of leaving the
                # moment the last song ends; /play then continues instantly.
                if self._schedule_idle_leave(client, chat_id):
                    return
                return await client.leave_call(chat_id, close=False)
        except Exception:
            try:
                await _clear_(chat_id)
                return await client.leave_call(chat_id, close=False)
            except Exception:
                return
        queued = check[0]["file"]
        # A real track is about to start: cancel any pending idle leave.
        self._cancel_idle_leave(chat_id)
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
        # Keep the "video chat" flag in sync with what is actually playing so
        # /vplay keeps sending video when the queue advances.
        try:
            if video:
                await add_active_video_chat(chat_id)
            else:
                await remove_active_video_chat(chat_id)
        except Exception:
            pass
        if "live_" in queued:
            n, link = await YouTube.video(videoid, True)
            if n == 0:
                return await app.send_message(
                    original_chat_id,
                    text=_["call_6"],
                )
            stream = self._build_stream(link, video=video)
            try:
                if await self._leave_if_autoend_expired(client, chat_id):
                    return
                await self._play_on_assistant(client, chat_id, stream)
            except Exception:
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
                )
            except Exception as e:
                LOGGER(__name__).error(
                    f"[change_stream] download failed for {videoid}: "
                    f"{type(e).__name__}: {e}"
                )
                return await mystic.edit_text(
                    _["call_6"], disable_web_page_preview=True
                )
            if not file_path:
                LOGGER(__name__).error(
                    f"[change_stream] download returned no file for {videoid}"
                )
                return await mystic.edit_text(
                    _["call_6"], disable_web_page_preview=True
                )
            stream = self._build_stream(file_path, video=video)
            try:
                if await self._leave_if_autoend_expired(client, chat_id):
                    return
                await self._play_on_assistant(client, chat_id, stream)
            except Exception:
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
            stream = self._build_stream(videoid, video=video)
            try:
                if await self._leave_if_autoend_expired(client, chat_id):
                    return
                await self._play_on_assistant(client, chat_id, stream)
            except Exception:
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
            stream = self._build_stream(queued, video=video)
            try:
                if await self._leave_if_autoend_expired(client, chat_id):
                    return
                await self._play_on_assistant(client, chat_id, stream)
            except Exception:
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
        clients = [
            (config.STRING1, self.one),
            (config.STRING2, self.two),
            (config.STRING3, self.three),
            (config.STRING4, self.four),
            (config.STRING5, self.five),
            (config.STRING6, self.six),
            (config.STRING7, self.seven),
        ]
        values = []
        for session, client in clients:
            if not session:
                continue
            try:
                values.append(float(await client.ping))
            except Exception:
                continue
        return str(round(sum(values) / len(values), 3)) if values else "0"

    async def start(self):
        LOGGER(__name__).info("Starting PyTgCalls Client...\n")
        from SHUKLAMUSIC.core.userbot import assistantids, assistants

        clients = [
            (1, self.one, self.userbot1),
            (2, self.two, self.userbot2),
            (3, self.three, self.userbot3),
            (4, self.four, self.userbot4),
            (5, self.five, self.userbot5),
            (6, self.six, self.userbot6),
            (7, self.seven, self.userbot7),
        ]
        for slot, call_client, user_client in clients:
            if slot not in assistants:
                continue
            try:
                await call_client.start()
            except Exception as exc:
                LOGGER(__name__).warning(
                    f"PyTgCalls assistant {slot} failed to start "
                    f"({type(exc).__name__}); other bot features will continue."
                )
                assistants.remove(slot)
                user_id = getattr(user_client, "id", None)
                if user_id in assistantids:
                    assistantids.remove(user_id)
                try:
                    await call_client.stop()
                except Exception:
                    pass

        if not assistants:
            LOGGER(__name__).warning(
                "No voice-call assistant is available; Telegram bot commands remain online."
            )

    async def decorators(self):
        from SHUKLAMUSIC.core.userbot import assistants

        for slot, client in [
            (1, self.one),
            (2, self.two),
            (3, self.three),
            (4, self.four),
            (5, self.five),
            (6, self.six),
            (7, self.seven),
        ]:
            if slot not in assistants:
                continue
            @client.on_update()
            async def _update_handler(_, update: types.Update, _client=client):
                if isinstance(update, types.StreamEnded):
                    # A video track can end/report independently while the
                    # audio track is still playing. Treating that event as a
                    # full stream end makes VPlay leave the VC (often before
                    # the queue item has even been written). Audio is the
                    # authoritative end event because every music stream
                    # requires an audio track.
                    if update.stream_type != types.StreamEnded.Type.AUDIO:
                        return
                    # Debounce duplicated end events for the same chat.
                    now = time.monotonic()
                    last = stream_end_guard.get(update.chat_id, 0.0)
                    if now - last < STREAM_END_DEBOUNCE_SECONDS:
                        LOGGER(__name__).info(
                            f"[stream] duplicate StreamEnded ignored for "
                            f"{update.chat_id} ({now - last:.2f}s)"
                        )
                        return
                    stream_end_guard[update.chat_id] = now
                    await self.change_stream(_client, update.chat_id)
                elif isinstance(update, types.ChatUpdate):
                    if update.status in [
                        types.ChatUpdate.Status.KICKED,
                        types.ChatUpdate.Status.CLOSED_VOICE_CHAT,
                    ]:
                        await self.stop_stream(update.chat_id)

SHUKLA = Call()
