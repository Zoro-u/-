# -----------------------------------------------
# SHUKLAMUSIC / DHRUV X RADHA Music Bot
# -----------------------------------------------
import asyncio
import errno
import importlib
import os
from aiohttp import web
from pyrogram import idle
from pytgcalls.exceptions import NoActiveGroupCall
import config
from SHUKLAMUSIC import LOGGER, app, userbot
from SHUKLAMUSIC.core.call import SHUKLA, call_ready
from SHUKLAMUSIC.misc import sudo
from SHUKLAMUSIC.plugins import ALL_MODULES
from SHUKLAMUSIC.utils.database import get_banned_users, get_gbanned
from SHUKLAMUSIC.plugins.tools.vclogger import initialize_vc_logger
from SHUKLAMUSIC.core.commands import register_bot_commands
from pyrogram.errors import FloodWait


# ── Keep-alive web server ─────────────────────────────────────────────────────
async def _ping(request):
    return web.Response(
        text='{"status":"ok","bot":"BADDIE MUSIC"}',
        content_type="application/json",
    )

async def start_keepalive():
    """Start a lightweight HTTP server so the repl stays alive via pings."""
    _app = web.Application()
    _app.router.add_get("/", _ping)
    _app.router.add_get("/ping", _ping)
    runner = web.AppRunner(_app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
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


def _is_secondary_runner() -> bool:
    """Return True only when this instance is *explicitly* a standby replica.

    Default is PRIMARY. Previously the bot required PRIMARY_RUNNER=1, so any
    host that did not set that variable (Railway, Koyeb, Heroku, VPS, ...)
    silently idled in keep-alive mode and the bot never started at all.
    Set SECONDARY_RUNNER=1 (or PRIMARY_RUNNER=0) to opt into standby mode.
    """
    if os.environ.get("SECONDARY_RUNNER", "0").strip().lower() in {"1", "true", "yes"}:
        return True
    return os.environ.get("PRIMARY_RUNNER", "").strip() == "0"


_INSTANCE_LOCK_FD = None


async def _acquire_single_instance_lock():
    """Ensure two Python bot processes on the same container never connect concurrently
    with the same STRING_SESSION (which would cause Telegram 406 AUTH_KEY_DUPLICATED)."""
    global _INSTANCE_LOCK_FD
    try:
        import fcntl
        lock_file = open("/tmp/shuklamusic_instance.lock", "w")
        for _ in range(30):
            try:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                lock_file.write(str(os.getpid()))
                lock_file.flush()
                _INSTANCE_LOCK_FD = lock_file
                return
            except BlockingIOError:
                await asyncio.sleep(0.5)
    except Exception:
        pass


async def _start_optional_services():
    """Start assistants and voice services without blocking bot commands."""
    try:
        await userbot.start()
    except Exception as ex:
        call_ready.set()
        LOGGER("SHUKLAMUSIC").error(
            f"Assistant startup failed; bot commands remain available: {type(ex).__name__}: {ex}"
        )
        return
    try:
        if config.STRING1 and getattr(userbot.one, "id", None):
            try:
                await app.add_chat_members(config.LOGGER_ID, userbot.one.id)
            except Exception:
                try:
                    inv = await app.export_chat_invite_link(config.LOGGER_ID)
                    if inv:
                        await userbot.one.join_chat(inv)
                except Exception:
                    pass
    except Exception:
        pass
    if not getattr(app, "startup_log_sent", False):
        startup_text = (
            f"<u><b>» {app.mention} ʙᴏᴛ sᴛᴀʀᴛᴇᴅ :</b></u>\n\n"
            f"ɪᴅ : <code>{app.id}</code>\n"
            f"ɴᴀᴍᴇ : {app.name}\n"
            f"ᴜsᴇʀɴᴀᴍᴇ : @{app.username}"
        )
        try:
            await app.send_message(config.LOGGER_ID, startup_text)
            app.startup_log_sent = True
        except Exception:
            pass
    try:
        await SHUKLA.start()
        try:
            await SHUKLA.stream_call("https://te.legra.ph/file/29f784eb49d230ab62e9e.mp4")
        except NoActiveGroupCall:
            LOGGER("SHUKLAMUSIC").warning("No active voice chat in LOGGER_ID; startup audio skipped.")
        except Exception:
            pass
        await SHUKLA.decorators()
        await initialize_vc_logger()
        try:
            from SHUKLAMUSIC.plugins.sudo.addsession import restore_dynamic_sessions
            await restore_dynamic_sessions()
        except Exception:
            pass
    except Exception as ex:
        LOGGER("SHUKLAMUSIC").error(
            f"Voice service startup failed; bot commands remain available: {type(ex).__name__}: {ex}"
        )


async def init():
    await _acquire_single_instance_lock()
    # Start the health/keep-alive server first so platform health checks pass
    # while Telegram login is still in progress.
    await start_keepalive()

    if _is_secondary_runner():
        LOGGER("SHUKLAMUSIC").warning(
            "Standby replica mode is ON (SECONDARY_RUNNER=1 / PRIMARY_RUNNER=0). "
            "This instance only serves health checks and will NOT start the bot. "
            "Unset that variable to run the bot here."
        )
        while True:
            await asyncio.sleep(3600)

    await sudo()
    try:
        users = await get_gbanned()
        for user_id in users:
            pass
        users = await get_banned_users()
        for user_id in users:
            pass
    except:
        pass
    while True:
        try:
            await app.start()
            break
        except FloodWait as error:
            wait_seconds = int(getattr(error, "value", 60)) + 5
            wait_minutes = max(1, (wait_seconds + 59) // 60)
            LOGGER("SHUKLAMUSIC").warning(
                f"Telegram rate-limited bot login (FloodWait {wait_seconds}s / ~{wait_minutes}m). "
                f"Waiting {wait_seconds}s and automatically starting as soon as cooldown expires..."
            )
            await asyncio.sleep(wait_seconds)
        except Exception as error:
            # Never crash the whole process on a login hiccup — retry forever.
            err = f"{type(error).__name__}: {error}"
            if "AUTH_KEY_DUPLICATED" in err.upper():
                LOGGER("SHUKLAMUSIC").error(
                    "Bot token/session is running on another server (AUTH_KEY_DUPLICATED). "
                    "Stop the other deployment or use a different BOT_TOKEN. Retrying in 60s..."
                )
            else:
                LOGGER("SHUKLAMUSIC").error(f"Bot login failed ({err}). Retrying in 30s...")
            await asyncio.sleep(60 if "AUTH_KEY_DUPLICATED" in err.upper() else 30)
    for all_module in ALL_MODULES:
        try:
            importlib.import_module("SHUKLAMUSIC.plugins" + all_module)
        except Exception as ex:
            LOGGER("SHUKLAMUSIC.plugins").error(
                f"Plugin {all_module} failed to load; continuing with other commands: "
                f"{type(ex).__name__}: {ex}"
            )
    LOGGER("SHUKLAMUSIC.plugins").info("All Features Loaded!")
    try:
        await asyncio.wait_for(register_bot_commands(), timeout=15)
    except Exception as ex:
        LOGGER("SHUKLAMUSIC").warning(f"Command menu registration skipped: {type(ex).__name__}: {ex}")
    asyncio.create_task(_start_optional_services(), name="optional-voice-services")
    LOGGER("SHUKLAMUSIC").info("Bot command handlers are ready; assistant services are starting in background.")
    await idle()
    await app.stop()
    await userbot.stop()
    LOGGER("SHUKLAMUSIC").info("Bot stopped.")


if __name__ == "__main__":
    # The package bootstrap creates the uvloop required by Pyrogram before
    # imports. Reuse that same loop so Pyrogram dispatcher shutdown stays on
    # the loop where it was created.
    asyncio.get_event_loop().run_until_complete(init())
