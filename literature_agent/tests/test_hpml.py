"""Regression checks for retrieval, shared calls, and durable event writes."""

import random
import sqlite3
import tempfile
import unittest
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event
from unittest.mock import Mock, patch

from literature_agent.agent import LiteratureAgent
from literature_agent.config import Settings
from literature_agent.core import retrieve
from literature_agent.documents import document
from literature_agent.index import LocalSearch
from literature_agent.models import CachedModel, Completion
from literature_agent.simulator import contract, describe_requirements, input_schema
from literature_agent.storage import Store


class RetrievalTests(unittest.TestCase):
    def test_exact_ranking(self):
        rng = random.Random(47)
        words = ["pump", "heat", "flow", "振动", "pressure", "air", ""]
        docs = [
            document(
                i, "pump" if i % 2 else "", [" ".join(rng.choices(words, k=i % 10))]
            )
            for i in range(100)
        ]
        for corpus in [[], docs[:1], docs]:
            index = LocalSearch(corpus)
            for query in [
                "",
                "pump pump",
                "missing",
                "振动",
                "heat pump flow pressure",
                "pump air",
            ]:
                for k in (1, 5, 120):
                    self.assertEqual(index.search(query, k), retrieve(query, corpus, k))

    def test_eviction_isolation_and_limit(self):
        doc = document(1, "pump", "Heat.")
        index = LocalSearch([doc], 1)
        result, hit = index.lookup("pump", 1)
        self.assertFalse(hit)
        result[0]["locators"].clear()
        self.assertTrue(index.lookup("pump", 1)[1])
        self.assertTrue(index.search("pump", 1)[0]["locators"])
        self.assertFalse(index.lookup("pump", 2)[1])
        self.assertFalse(index.lookup("pump", 1)[1])
        self.assertEqual(LocalSearch([]).lookup("pump", 1), ([], False))
        disabled = LocalSearch([doc], 0)
        for _ in range(2):
            self.assertFalse(disabled.lookup("pump", 1)[1])
        for bad in (-1, 4097, True, 0.5):
            with self.assertRaises(ValueError):
                Settings(local_cache_size=bad).validate()

    def test_schema_isolation(self):
        relation = dict(asset="pump", fault="bearing wear", sensor="temperature")
        for fn in (contract, input_schema, lambda: describe_requirements(relation)):
            original = fn()
            changed = fn()
            for value in changed.values():
                if isinstance(value, (dict, list)):
                    value.clear()
            self.assertEqual(original, fn())


class StoreTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cfg = Settings(data_dir=directory.name)
        self.store = Store(directory.name)

    def test_simultaneous_requests(self):
        agent = LiteratureAgent(self.cfg)
        with ThreadPoolExecutor(4) as pool:
            reports = list(
                pool.map(lambda i: agent.verify("pump heat", dry_run=True), range(8))
            )
        self.assertEqual(len({r["run_id"] for r in reports}), 8)
        for report in reports:
            data = self.store.events(report["run_id"])
            events = data["events"]
            self.assertEqual(
                [e["sequence"] for e in events], list(range(1, len(events) + 1))
            )
            self.assertEqual(events[-1]["type"], "run_finished")
            self.assertEqual(data["state"]["status"], events[-1]["status"])
        self.assertGreater(
            agent.verify("pump heat", dry_run=True)["metrics"]["search_cache_hits"], 0
        )

    def test_atomic_rollback(self):
        with self.store.session() as db:
            with self.store.session() as nested:
                self.assertIs(db, nested)
            self.store.append_event("run", {"type": "one"}, {"step": 1})
            with self.assertRaises(TypeError):
                self.store.append_event("run", {"type": "two"}, {"bad": set()})
            self.assertFalse(db.in_transaction)
        with self.assertRaises(sqlite3.ProgrammingError):
            db.execute("SELECT 1")
        data = self.store.events("run")
        self.assertEqual(data["state"], {"step": 1})
        self.assertEqual(len(data["events"]), 1)

    def test_model_sharing_and_retry(self):
        waiting = Event()

        class ObservedFuture(Future):
            def result(self, *args, **kwargs):
                waiting.set()
                return super().result(*args, **kwargs)

        client = Mock(model="test", identity="unique")
        model = CachedModel(client, self.store)

        def generate(*args):
            self.assertTrue(waiting.wait(5))
            return Completion("ok", {"input_tokens": 7})

        client.generate.side_effect = generate
        with (
            patch("literature_agent.storage.Future", ObservedFuture),
            ThreadPoolExecutor(2) as pool,
        ):
            results = list(pool.map(lambda i: model.generate([], {}), range(2)))
        self.assertEqual(client.generate.call_count, 1)
        self.assertEqual(sum(r.cached for r in results), 1)
        self.assertEqual(sum(r.usage["input_tokens"] for r in results), 7)
        self.assertTrue(model.generate([], {}).cached)
        client.generate.side_effect = [
            ValueError(),
            Completion("retry"),
            Completion("disabled"),
        ]
        with self.assertRaises(ValueError):
            model.generate([], {"other": 1})
        self.assertEqual(model.generate([], {"other": 1}).text, "retry")
        self.assertEqual(
            CachedModel(client, self.store, False).generate([], {}).text, "disabled"
        )

    def test_expiry_and_mutation(self):
        load = Mock(return_value={"items": [1]})
        self.store.cache("test", "k", {}, -1)
        value, hit = self.store.get_or_compute("test", "k", 10, load)
        self.assertFalse(hit)
        value["items"].clear()
        self.assertEqual(
            self.store.get_or_compute("test", "k", 10, load), ({"items": [1]}, True)
        )
        load.assert_called_once()
