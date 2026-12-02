"""Tests for the safe background-task helpers used by plugin modules."""

import asyncio
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from SHUKLAMUSIC.utils import tasks


class SpawnTests(unittest.TestCase):
    def test_spawn_inside_running_loop(self):
        async def main():
            ran = []

            async def work():
                ran.append(True)

            task = tasks.spawn(work(), name="unit-work")
            self.assertIsNotNone(task)
            await task
            self.assertEqual(ran, [True])

        asyncio.run(main())

    def test_spawn_outside_loop_does_not_raise(self):
        async def work():
            return "done"

        task = tasks.spawn(work(), name="outside-loop")
        # Either a task was created or the coroutine was queued - never raise.
        self.assertIsNotNone(task)
        self.assertEqual(task.get_loop().run_until_complete(task), "done")

    def test_flush_pending_starts_scheduler_like_object(self):
        class FakeScheduler:
            def __init__(self):
                self.running = False
                self.starts = 0

            def start(self):
                self.starts += 1
                self.running = True

        scheduler = FakeScheduler()
        tasks._PENDING_SCHEDULERS.append(scheduler)
        tasks.flush_pending()
        self.assertTrue(scheduler.running)
        self.assertNotIn(scheduler, tasks._PENDING_SCHEDULERS)


if __name__ == "__main__":
    unittest.main()


class CancelAllTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancel_all_stops_pending_loops(self):
        from SHUKLAMUSIC.utils.tasks import cancel_all_async, spawn

        started = []

        async def loop():
            started.append(1)
            while True:
                await asyncio.sleep(3600)

        task = spawn(loop(), name="test-loop")
        await asyncio.sleep(0.05)
        self.assertEqual(started, [1])
        self.assertFalse(task.done())

        cancelled = await cancel_all_async(timeout=2.0)

        self.assertGreaterEqual(cancelled, 1)
        self.assertTrue(task.cancelled() or task.done())
