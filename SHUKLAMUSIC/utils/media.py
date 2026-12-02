"""Small media-inspection helpers used by voice-chat playback."""

import asyncio
import os


async def has_video_stream(path: str, timeout: float = 20.0) -> bool:
    """Return True only when ffprobe finds an actual video stream in ``path``.

    File extensions and MIME types are not enough: some download providers
    return an audio-only MP4 (or an error payload) for a video request.
    """
    if not path or not os.path.isfile(path):
        return False

    process = None
    try:
        process = await asyncio.create_subprocess_exec(
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_type",
            "-of",
            "csv=p=0",
            path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        if process is not None and process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            try:
                await process.wait()
            except Exception:
                pass
        return False
    except OSError:
        return False

    if process.returncode != 0:
        return False
    return any(line.strip().lower() == b"video" for line in stdout.splitlines())
