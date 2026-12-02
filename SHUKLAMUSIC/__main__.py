# -----------------------------------------------
# SHUKLAMUSIC / DHRUV X RADHA Music Bot
# -----------------------------------------------
import asyncio
import errno
import importlib
import os
import sys
import time
import traceback
from aiohttp import web
from pyrogram import filters, idle
from pytgcalls.exceptions import NoActiveGroupCall
import config
from SHUKLAMUSIC import LOGGER, app, userbot
from SHUKLAMUSIC.core.call import SHUKLA
from SHUKLAMUSIC.misc import sudo
from SHUKLAMUSIC.plugins import ALL_MODULES
from SHUKLAMUSIC.utils.database import get_banned_users, get_gbanned
from SHUKLAMUSIC.plugins.tools.vclogger import initialize_vc_logger
from SHUKLAMUSIC.core.commands import register_bot_commands
from pyrogram.errors import FloodWait

# Errors that mean "the credentials are wrong", retrying will never help.
_FATAL_AUTH_ERRORS = (
    "AuthKeyUnregistered",
    "AuthKeyInvalid",
    "AccessTokenExpired",
    "AccessTokenInvalid",
    "ApiIdInvalid",
    "ApiIdPublishedFlood",
    "UserDeactivated",
    "UserDeactivatedBan",
    "Unauthorized",
)


# ── Keep-alive web server ──────────────────────────────────────────────────
async def _ping(request):
    return web.Response(
        text='{"status":"ok","bot":"ROSUMI MUSIC BOT"}',
        content_type="application/json",
    )


def _keepalive_port() -> int:
    """Port the hosting platform expects us to listen on."""
    for name in ("PORT", "REPLIT_PORT", "SERVER_PORT"):
        raw = os.environ.get(name)
        if raw and str(raw).strip().isdigit():
            return int(str(raw).strip())
    return 8080


async def start_keepalive():
    """Start a lightweight HTTP server so the repl stays alive via pings."""
    _app = web.Application()
    _app.router.add_get("/", _ping)
    _app.router.add_get("/ping", _ping)
    _app.router.add_get("/health", _ping)
    runner = web.AppRunner(_app)
    await runner.setup()
    port = _keepalive_port()
    site = web.TCPSite(runner, "0.0.0.0", port)
    try:
        await site.start()
    except OSError as error:
        await runner.cleanup()
        if error.errno != errno.EADDRINUSE:
            raise
        LOGGER("SHUKLAMUSIC").warning(
            f"Keep-alive port {port} is already in use; "
            "continuing without starting a second HTTP listener."
        )
        return
    LOGGER("SHUKLAMUSIC").info(f"Keep-alive server started on port {port}")


# ── Startup helpers ────────────────────────────────────────────────────────
def _log_environment():
    LOGGER("SHUKLAMUSIC").info(
        "Boot diagnostics | python=%s | port=%s | api_id=%s | bot_token=%s | "
        "mongo=%s | string_sessions=%d | logger_id=%s",
        sys.version.split()[0],
        _keepalive_port(),
        "set" if config.API_ID else "MISSING",
        "set" if config.BOT_TOKEN else "MISSING",
        "set" if config.MONGO_DB_URI else "not set (in-memory fallback)",
        sum(
            1
            for value in (
                config.STRING1,
                config.STRING2,
                config.STRING3,
                config.STRING4,
                config.STRING5,
                config.STRING6,
                config.STRING7,
            )
            if value
        ),
        config.LOGGER_ID,
    )


async def _notify_fatal(error):
    """Best-effort: post the crash reason to the log group."""
    try:
        if not getattr(app, "is_connected", False):
            return
        await app.send_message(
            config.LOGGER_ID,
            "⚠️ <b>Bot startup failed</b>\n\n"
            f"<code>{type(error).__name__}: {error}</code>\n\n"
            "Check the deployment console for the full traceback.",
        )
    except Exception:
        pass


async def _start_bot_client():
    """Start the main bot, retrying transient Telegram/network failures."""
    def _state(**kwargs):
        try:
            import runtime_state

            runtime_state.update(**kwargs)
        except Exception:
            pass

    missing = [
        name
        for name, value in (
            ("API_ID", config.API_ID),
            ("API_HASH", config.API_HASH),
            ("BOT_TOKEN", config.BOT_TOKEN),
        )
        if not value
    ]
    if missing:
        LOGGER("SHUKLAMUSIC").error(
            "Missing required secret(s): %s. Add them in Replit Secrets "
            "(Tools -> Secrets) and restart the bot.",
            ", ".join(missing),
        )
        _state(status="error", error=f"Missing secret(s): {', '.join(missing)}")
        return False

    last_error = None
    for attempt in range(1, 4):
        try:
            await app.start()
            _state(status="online", error=None, attempts=attempt)
            return True
        except FloodWait as error:
            wait_seconds = int(getattr(error, "value", 0))
            wait_minutes = max(1, (wait_seconds + 59) // 60)
            LOGGER("SHUKLAMUSIC").warning(
                "Telegram temporarily rate-limited bot authentication "
                f"(retry after about {wait_minutes} minutes); shutting down cleanly."
            )
            _state(
                status="floodwait",
                error=f"FloodWait {wait_seconds}s",
                attempts=attempt,
            )
            return False
        except Exception as error:
            last_error = error
            name = type(error).__name__
            if name in _FATAL_AUTH_ERRORS:
                LOGGER("SHUKLAMUSIC").error(
                    f"Bot authentication failed ({name}: {error}). "
                    "Check BOT_TOKEN / API_ID / API_HASH secrets."
                )
                _state(status="error", error=f"{name}: {error}", attempts=attempt)
                return False
            LOGGER("SHUKLAMUSIC").warning(
                f"Bot start attempt {attempt}/3 failed "
                f"({name}: {error}); retrying in 5s..."
            )
            _state(status="retrying", error=f"{name}: {error}", attempts=attempt)
            await asyncio.sleep(5)
    LOGGER("SHUKLAMUSIC").error(
        f"Bot could not start after 3 attempts: "
        f"{type(last_error).__name__}: {last_error}"
    )
    _state(
        status="error",
        error=f"{type(last_error).__name__}: {last_error}",
        attempts=3,
    )
    return False


async def init():
    # Start the HTTP listener FIRST: Replit/Heroku health checks kill the
    # deployment if the port is not open while the bot is still connecting.
    try:
        await start_keepalive()
    except Exception as error:
        LOGGER("SHUKLAMUSIC").warning(
            f"Keep-alive server could not start "
            f"({type(error).__name__}: {error}); continuing anyway."
        )

    _log_environment()

    if not any(
        (
            config.STRING1,
            config.STRING2,
            config.STRING3,
            config.STRING4,
            config.STRING5,
            config.STRING6,
            config.STRING7,
        )
    ):
        LOGGER(__name__).warning(
            "No assistant STRING_SESSION is configured. Starting the Telegram bot "
            "without voice-chat playback; add a valid assistant session to enable music."
        )

    await sudo()
    # ── Enable the action logger by default so every play/settings/download
    #    /autoplay/chatbot action lands in the log channel. Admins can still
    #    turn it off with /logger disable.
    try:
        from SHUKLAMUSIC.utils.database import add_on, is_on_off
        if config.LOGGER_ID and not await is_on_off(2):
            await add_on(2)
            LOGGER("SHUKLAMUSIC").info("Logger enabled by default (on_off=2).")
    except Exception as e:
        LOGGER("SHUKLAMUSIC").warning(f"Could not enable default logger: {e}")
    try:
        users = await get_gbanned()
        for user_id in users:
            pass
        users = await get_banned_users()
        for user_id in users:
            pass
    except Exception:
        pass

    start_plugin_loaded = False
    for all_module in ALL_MODULES:
        module_name = "SHUKLAMUSIC.plugins" + all_module
        try:
            importlib.import_module(module_name)
        except Exception as error:
            LOGGER("SHUKLAMUSIC.plugins").error(
                f"Plugin import failed for {module_name}: "
                f"{type(error).__name__}: {error}"
            )
            continue
        if module_name == "SHUKLAMUSIC.plugins.bot.start":
            start_plugin_loaded = True

    # Plugins may have queued background loops/schedulers while the loop was
    # not yet available; attach them now that we are inside the event loop.
    try:
        from SHUKLAMUSIC.utils.tasks import flush_pending
        flush_pending()
    except Exception as error:
        LOGGER("SHUKLAMUSIC").warning(
            f"Could not start queued background tasks: "
            f"{type(error).__name__}: {error}"
        )

    if not start_plugin_loaded:
        @app.on_message(filters.command(["start"]) & filters.private)
        async def _start_fallback(_client, message):
            await message.reply_text(
                "⚠️ Bot online hai, lekin start menu load nahi hua. "
                "Owner ko plugin import error check karna hoga."
            )

    # Safety net: if a private command handler crashes or hangs, still answer
    # the user instead of leaving them with total silence.
    try:
        from SHUKLAMUSIC.utils.respond_guard import install as install_reply_guard
        install_reply_guard(app)
        LOGGER("SHUKLAMUSIC").info("Private-chat reply watchdog installed.")
    except Exception as error:
        LOGGER("SHUKLAMUSIC").warning(
            f"Could not install reply watchdog: {type(error).__name__}: {error}"
        )

    if not await _start_bot_client():
        # Non-zero exit so the hosting platform restarts the process instead of
        # leaving a "successfully finished" dead deployment.
        raise RuntimeError(
            "Telegram client could not start; see the log lines above."
        )

    LOGGER("SHUKLAMUSIC.plugins").info("All Features Loaded!")

    try:
        import runtime_state

        runtime_state.update(
            status="online",
            handlers=sum(len(group) for group in app.dispatcher.groups.values()),
        )
    except Exception:
        pass

    # Send the "BOT STARTED" notice immediately after the client is live, before
    # any optional voice-chat work that could hang or raise.
    try:
        await app.notify_started_once()
    except Exception as error:
        LOGGER("SHUKLAMUSIC").warning(
            f"Startup notification failed: {type(error).__name__}: {error}"
        )

    # Everything below is optional: a failure here must never stop the bot.
    try:
        await register_bot_commands()
    except Exception as error:
        LOGGER("SHUKLAMUSIC").warning(
            f"Could not register bot commands: {type(error).__name__}: {error}"
        )

    try:
        await userbot.start()
    except Exception as error:
        LOGGER("SHUKLAMUSIC").warning(
            f"Assistant startup error: {type(error).__name__}: {error}"
        )

    try:
        from SHUKLAMUSIC.core.userbot import assistants as _assistants

        LOGGER("SHUKLAMUSIC").info(
            f"Assistants online: {len(_assistants)} ({_assistants or 'none'})."
        )
        if not _assistants:
            LOGGER("SHUKLAMUSIC").error(
                "No assistant session is online, so /play cannot stream. "
                "Add a valid STRING_SESSION variable and restart."
            )
        try:
            import runtime_state

            runtime_state.update(assistants=len(_assistants))
        except Exception:
            pass
    except Exception:
        pass

    try:
        await SHUKLA.start()
    except Exception as error:
        LOGGER("SHUKLAMUSIC").warning(
            f"PyTgCalls startup error: {type(error).__name__}: {error}"
        )

    try:
        await SHUKLA.stream_call("https://te.legra.ph/file/29f784eb49d230ab62e9e.mp4")
    except NoActiveGroupCall:
        LOGGER("SHUKLAMUSIC").error(
            "No active voice chat in LOGGER_ID; continuing without startup audio."
        )
    except Exception:
        pass

    try:
        await SHUKLA.decorators()
    except Exception as error:
        LOGGER("SHUKLAMUSIC").warning(
            f"Could not attach stream decorators: {type(error).__name__}: {error}"
        )

    try:
        await initialize_vc_logger()
    except Exception as error:
        LOGGER("SHUKLAMUSIC").warning(
            f"VC logger init failed: {type(error).__name__}: {error}"
        )

    # Restore any dynamic sessions added via /addsession
    try:
        from SHUKLAMUSIC.plugins.sudo.addsession import restore_dynamic_sessions
        await restore_dynamic_sessions()
    except Exception:
        pass

    LOGGER("SHUKLAMUSIC").info("Bot fully started!")

    await idle()

    # Cancel every background loop we own (auto-chatfight, heartbeat, seeker...)
    # before closing clients, otherwise asyncio prints
    # "Task was destroyed but it is pending" for each one.
    try:
        from SHUKLAMUSIC.utils.tasks import cancel_all_async

        cancelled = await cancel_all_async(timeout=5.0)
        if cancelled:
            LOGGER("SHUKLAMUSIC").info(
                f"Cancelled {cancelled} background task(s) for a clean shutdown."
            )
    except Exception as error:
        LOGGER("SHUKLAMUSIC").warning(
            f"Could not cancel background tasks: {type(error).__name__}: {error}"
        )

    try:
        await app.stop()
    except Exception:
        pass
    try:
        await userbot.stop()
    except Exception:
        pass
    LOGGER("SHUKLAMUSIC").info("Bot stopped.")


def _get_or_create_loop():
    """Return a usable event loop on Python 3.10 - 3.14."""
    try:
        return asyncio.get_running_loop()
    except RuntimeError:
        pass
    try:
        return asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        return loop


def main():
    # Unbuffered output so Replit/Docker consoles show logs immediately.
    try:
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)
    except Exception:
        pass

    print(
        f"[Boot] DHRUV X RADHA starting | python {sys.version.split()[0]} | "
        f"pid {os.getpid()}",
        flush=True,
    )

    loop = _get_or_create_loop()
    try:
        loop.run_until_complete(init())
    except KeyboardInterrupt:
        LOGGER("SHUKLAMUSIC").info("Shutdown requested (KeyboardInterrupt).")
    except SystemExit:
        raise
    except BaseException as error:
        trace = traceback.format_exc()
        print(trace, file=sys.stderr, flush=True)
        try:
            LOGGER("SHUKLAMUSIC").error(f"FATAL startup error:\n{trace}")
        except Exception:
            pass
        try:
            loop.run_until_complete(_notify_fatal(error))
        except Exception:
            pass
        # Give the log file handler a moment to flush before exiting.
        time.sleep(0.5)
        raise SystemExit(1)
    finally:
        try:
            if not loop.is_closed():
                loop.close()
        except Exception:
            pass


if __name__ == "__main__":
    # The package bootstrap creates the uvloop required by Pyrogram before
    # imports. Reuse that same loop so Pyrogram dispatcher shutdown stays on
    # the loop where it was created.
    main()
