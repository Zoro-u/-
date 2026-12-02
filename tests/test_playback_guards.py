"""Focused regression tests for voice-chat playback guards."""

import asyncio
import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch


ROOT = Path(__file__).resolve().parents[1]


def _load_module(name, relative_path):
    path = ROOT / relative_path
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


media = _load_module("playback_media_helpers", "SHUKLAMUSIC/utils/media.py")
lifecycle = _load_module(
    "playback_lifecycle_helpers", "SHUKLAMUSIC/utils/stream/lifecycle.py"
)


class VideoProbeTests(unittest.IsolatedAsyncioTestCase):
    async def test_accepts_file_with_video_stream(self):
        with tempfile.NamedTemporaryFile() as media_file:
            process = SimpleNamespace(
                returncode=0,
                communicate=AsyncMock(return_value=(b"video\n", b"")),
            )
            with patch.object(
                asyncio, "create_subprocess_exec", new=AsyncMock(return_value=process)
            ):
                self.assertTrue(await media.has_video_stream(media_file.name))

    async def test_rejects_audio_only_file_even_when_probe_succeeds(self):
        with tempfile.NamedTemporaryFile() as media_file:
            process = SimpleNamespace(
                returncode=0,
                communicate=AsyncMock(return_value=(b"", b"")),
            )
            with patch.object(
                asyncio, "create_subprocess_exec", new=AsyncMock(return_value=process)
            ):
                self.assertFalse(await media.has_video_stream(media_file.name))

    async def test_rejects_missing_file_without_running_probe(self):
        with patch.object(asyncio, "create_subprocess_exec", new=AsyncMock()) as probe:
            self.assertFalse(await media.has_video_stream("/missing/video.mp4"))
            probe.assert_not_awaited()

    async def test_probe_failure_is_reported_as_not_video(self):
        with tempfile.NamedTemporaryFile() as media_file:
            with patch.object(
                asyncio,
                "create_subprocess_exec",
                new=AsyncMock(side_effect=FileNotFoundError("ffprobe unavailable")),
            ):
                self.assertFalse(await media.has_video_stream(media_file.name))

    async def test_timed_out_probe_is_killed_and_reaped(self):
        with tempfile.NamedTemporaryFile() as media_file:
            process = SimpleNamespace(
                returncode=None,
                communicate=AsyncMock(side_effect=asyncio.TimeoutError),
                kill=Mock(),
                wait=AsyncMock(),
            )
            with patch.object(
                asyncio, "create_subprocess_exec", new=AsyncMock(return_value=process)
            ):
                self.assertFalse(await media.has_video_stream(media_file.name))
            process.kill.assert_called_once()
            process.wait.assert_awaited_once()


class AutoEndLifecycleTests(unittest.TestCase):
    def test_finite_track_is_allowed_to_finish(self):
        self.assertTrue(
            lifecycle.should_defer_autoend(
                [{"dur": "3:45", "seconds": 222, "streamtype": "audio"}]
            )
        )

    def test_short_finite_track_is_detected_from_duration(self):
        self.assertTrue(
            lifecycle.should_defer_autoend(
                [{"dur": "0:02", "seconds": 0, "streamtype": "video"}]
            )
        )

    def test_live_track_does_not_block_auto_end(self):
        self.assertFalse(
            lifecycle.should_defer_autoend(
                [{"dur": "Live Track", "seconds": 0, "streamtype": "video"}]
            )
        )

    def test_unknown_index_stream_does_not_block_auto_end(self):
        self.assertFalse(
            lifecycle.should_defer_autoend(
                [{"dur": "00:00", "seconds": 0, "streamtype": "video"}]
            )
        )

    def test_empty_queue_does_not_defer_auto_end(self):
        self.assertFalse(lifecycle.should_defer_autoend([]))


if __name__ == "__main__":
    unittest.main()
