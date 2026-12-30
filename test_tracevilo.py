import asyncio
import sqlite3
import unittest
from decimal import Decimal
from unittest.mock import Mock
from backend.agentpulse.store import SCHEMA, Event, ingest
from sdk.monitor import Monitor
from sdk.client import Client
from sdk.resume import Output, Run


class TestTrace(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(SCHEMA)
        self.client = Client()
        self.events = []
        self.client.send = lambda event: self.events.append(event) or True
        self.monitor = Monitor(self.client)

    def persist(self):
        for item in self.events:
            self.assertTrue(ingest(self.db, Event(**item)))

    def test_nested(self):
        @self.monitor
        def inner(value):
            return value
        @self.monitor
        def outer():
            return inner("private-input")
        self.assertEqual(outer(), "private-input")
        self.persist()
        self.assertNotIn("private-input", str(self.events))
        self.assertEqual(self.events[1]["parent_span_id"], self.events[0]["span_id"])
        self.assertEqual(self.db.execute("select status from workflows").fetchall(), [("success",)])

    def test_timeout(self):
        @self.monitor
        def broken():
            raise TimeoutError("sensitive-detail")
        with self.assertRaises(TimeoutError):
            broken()
        self.persist()
        self.assertNotIn("sensitive-detail", str(self.events))
        self.assertEqual(self.db.execute("select category from incidents").fetchone(), ("timeout",))

    def test_parallel(self):
        @self.monitor
        async def job(x):
            return x
        async def main():
            return await asyncio.gather(job(1), job(2))
        self.assertEqual(asyncio.run(main()), [1, 2])
        self.persist()
        self.assertEqual(len({e["trace_id"] for e in self.events}), 2)

    def test_offline(self):
        self.client.send = Mock(side_effect=OSError())
        with self.assertLogs("sdk.monitor"):
            self.assertEqual(self.monitor(lambda: 4)(), 4)

    def test_resume(self):
        first = Mock(return_value=Output([1], Decimal("0.31")))
        step = Mock(side_effect=[TimeoutError(), Output(3)])
        run = Run(None, [first, step])
        with self.assertRaises(TimeoutError):
            run.resume()
        self.assertEqual(run.resume(), (3, 1, Decimal("0.31")))
        first.assert_called_once()
        with self.assertRaises(RuntimeError):
            run.resume()

    def test_mutation(self):
        def change(items):
            if not items:
                items.append(2)
                raise ValueError
            return Output(items)
        run = Run([], [lambda items: Output(items), change])
        for _ in range(2):
            with self.assertRaises(ValueError):
                run.resume()

    def test_unknown_cost(self):
        run = Run(1, [Output, Mock(side_effect=[ValueError(), Output(2)])])
        with self.assertRaises(ValueError):
            run.resume()
        self.assertEqual(run.resume(), (2, 1, None))

    def test_bad_cost(self):
        for cost in ["NaN", "-1", "Infinity"]:
            with self.assertRaises(ValueError):
                Output(None, Decimal(cost))
