import asyncio
import unittest

from fetch_lab import local_server
from fetch_records import fetch_many, fetch_record


class FetchRecordsTests(unittest.IsolatedAsyncioTestCase):
    async def test_order_backpressure_and_limit(self):
        async with asyncio.timeout(5):
            async with local_server() as (port, state):
                report = await fetch_many(
                    "127.0.0.1", port, ["emma", "python", "odyssey"],
                    concurrency=1, queue_size=1,
                )
                self.assertEqual(
                    [book["title"] for book in report.records],
                    ["Emma", "Fluent Python", "The Odyssey"],
                )
                self.assertGreater(report.blocked_puts, 0)
                self.assertEqual(state.peak, 1)

    async def test_failed_worker_cancels_sibling(self):
        async with asyncio.timeout(5):
            async with local_server() as (port, state):
                with self.assertRaises(ExceptionGroup) as failure:
                    await fetch_many("127.0.0.1", port, ["wait", "bad"])
                self.assertEqual(len(failure.exception.exceptions), 1)
                self.assertIsInstance(failure.exception.exceptions[0], ValueError)
                await state.peer_closed.wait()

    async def test_deadline_closes_connection(self):
        async with asyncio.timeout(5):
            async with local_server() as (port, state):
                with self.assertRaises(TimeoutError):
                    await fetch_record("127.0.0.1", port, "wait", timeout=0.25)
                self.assertTrue(state.waiting.is_set())
                await state.peer_closed.wait()

    async def test_caller_cancellation_closes_connection(self):
        async with asyncio.timeout(5):
            async with local_server() as (port, state):
                task = asyncio.create_task(fetch_many("127.0.0.1", port, ["wait"]))
                try:
                    await state.waiting.wait()
                finally:
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
                await state.peer_closed.wait()


if __name__ == "__main__":
    unittest.main(verbosity=2)
