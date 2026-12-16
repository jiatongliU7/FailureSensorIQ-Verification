"""Independent-run order, budget/evidence equivalence, limits and batch transports."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
from threading import Barrier, Event, Lock, Timer
import time
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from literature_agent.agent import LiteratureAgent
from literature_agent.api import create_server
from literature_agent.concurrency import ordered_batch
from literature_agent.config import Settings
from literature_agent.models import Completion
from literature_agent.storage import Store
from literature_agent.simulator import validate_simulator_input
from benchmarks.strong_scaling import Activity, semantic_signature, fixture_values, ScriptedModel
from literature_agent.requirements import RequirementRegistry
from test_pipeline import Model, Provider, running_server
from test_requirements import RELATION, fixture_rules, fixture_doc, candidate


ROOT = Path(__file__).resolve().parents[1]
SELECTION = dict(severity=3, op=5, ambient_C=25, scenario_id='NOM')


class DeterministicParameterModel:
    model = identity = 'parallel-two-round-fixture'

    def generate(self, messages, schema):
        payload = json.loads(messages[1]['content'])
        doc = payload['documents'][0]
        fields = [x['id'] for x in payload['required_inputs']]
        if 'speed' in fields: fields = ['speed']
        positions = {x['text']: x['sentence_id'] for x in doc['sentences']}
        values = [candidate(field, doc_id=doc['doc_id'], sentence_ids=[
            positions[fixture_doc()['sentences'][candidate(field)['sentence_ids'][0]]]]) for field in fields]
        return Completion(json.dumps({'parameters': values, 'limitations': []}),
                          {'input_tokens': 10, 'output_tokens': 5, 'cost_usd': 0})


class ParameterProvider:
    name = 'parallel-parameter-fixture'

    def search(self, query, limit): return [fixture_doc()]


class CounterModel:
    model = identity = 'limited-model-fixture'

    def __init__(self): self.activity = Activity()

    def generate(self, messages, schema):
        with self.activity:
            time.sleep(.01)
            if messages[0]['content'] == 'fail': raise RuntimeError('fixture failure')
            return Completion('{}', {'input_tokens': 7, 'output_tokens': 0, 'cost_usd': 0})


class CounterProvider:
    name = 'limited-provider-fixture'

    def __init__(self): self.activity = Activity()

    def search(self, query, limit):
        with self.activity:
            time.sleep(.01)
            if query == 'fail': raise RuntimeError('fixture failure')
            return [fixture_doc()]


class SchedulingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(self.tmp.name)

    def test_dynamic_workers_return_input_order_and_reuse_thread_local_connection(self):
        release = Event()
        activity = Activity()
        completed, connections = [], {}
        lock = Lock()
        def function(index):
            from threading import get_ident
            with activity:
                db = self.store._thread.db
                self.assertFalse(db.in_transaction)
                with lock:
                    self.assertIs(connections.setdefault(get_ident(), db), db)
                if index == 0: self.assertTrue(release.wait(3))
                if index == 1:
                    with lock: completed.append(index)
                    release.set()
                else:
                    with lock: completed.append(index)
                return index * 2
        self.assertEqual(ordered_batch(list(range(8)), function, 2, self.store), list(range(0, 16, 2)))
        self.assertLess(completed.index(1), completed.index(0))
        self.assertEqual(activity.peak, 2)
        self.assertEqual(len(connections), 2)

    def test_default_serial_order_and_exception_stops_new_jobs(self):
        calls = []
        def function(index):
            calls.append(index)
            if index == 1: raise RuntimeError('one')
            return index
        with self.assertRaisesRegex(RuntimeError, 'one'):
            ordered_batch(list(range(8)), function, 1, self.store)
        self.assertEqual(calls, [0, 1])

    def test_parallel_failure_drains_inflight_without_starting_remaining_jobs(self):
        barrier, lock, calls = Barrier(2), Lock(), []
        def function(index):
            with lock: calls.append(index)
            barrier.wait(3)
            raise RuntimeError(str(index))
        with self.assertRaisesRegex(RuntimeError, '^0$'):
            ordered_batch(list(range(20)), function, 2, self.store)
        self.assertEqual(sorted(calls), [0, 1])

    def test_caller_interrupt_stops_dispatch_and_drains_only_inflight_work(self):
        release, lock, calls = Event(), Lock(), []
        class InterruptedPool(ThreadPoolExecutor):
            def submit(self, *args, **kwargs):
                future = super().submit(*args, **kwargs)
                if not getattr(self, 'interrupt_armed', False):
                    self.interrupt_armed = True
                    future.result = Mock(side_effect=KeyboardInterrupt())
                return future
        def function(index):
            with lock: calls.append(index)
            release.wait(3)
            return index
        timer = Timer(.05, release.set)
        timer.start()
        try:
            with patch('literature_agent.concurrency.ThreadPoolExecutor', InterruptedPool):
                with self.assertRaises(KeyboardInterrupt):
                    ordered_batch(list(range(20)), function, 2, self.store)
        finally:
            release.set(); timer.join()
        self.assertLessEqual(len(calls), 2)


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def cfg(self, name='run', **kwargs):
        return Settings(data_dir=str(Path(self.tmp.name) / name), **kwargs)

    def test_new_settings_are_bounded_and_default_batch_is_serial(self):
        self.assertEqual(Settings().batch_workers, 1)
        for key, bads in [('batch_workers', [0, 17, True, 2.5]),
                          ('max_search_concurrency', [0, 65, False]),
                          ('max_model_concurrency', [0, 65, True])]:
            for value in bads:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    Settings(**{key: value}).validate()

    def test_entire_batch_and_selection_validated_before_any_run(self):
        agent = LiteratureAgent(self.cfg(batch_workers=4))
        agent.prepare_simulation = Mock(side_effect=AssertionError('retrieval started'))
        agent.verify = Mock(side_effect=AssertionError('model started'))
        for relations, selection in [([RELATION, dict(RELATION, sensor=1)], SELECTION),
                                     ([RELATION], dict(SELECTION, op='OP05')),
                                     ([RELATION, RELATION], dict(SELECTION, run_id='reused_id')),
                                     ([dict(RELATION, fault='damaged seals'), RELATION],
                                      dict(SELECTION, variant='wear_ring'))]:
            with self.assertRaises(ValueError):
                agent.prepare_batch(relations, simulation_config=selection)
        with self.assertRaises(ValueError): agent.batch(['valid', {'claim': ''}])
        with self.assertRaises(ValueError): agent.batch(['valid'], dry_run=1)
        with self.assertRaises(ValueError): agent.prepare_batch([RELATION], dry_run=1)
        with self.assertRaises(ValueError): agent.prepare_batch([])
        with self.assertRaises(ValueError): agent.prepare_batch([RELATION] * 101)
        agent.verify.assert_not_called(); agent.prepare_simulation.assert_not_called()

    def test_two_round_parallel_prepare_matches_serial_prompts_evidence_and_budgets(self):
        path = Path(self.tmp.name) / 'profile.json'
        path.write_text(json.dumps(fixture_rules()))
        relations = [dict(RELATION, conditions=f'fixed load {i}', question_id=str(i), gold='SECRET_GOLD') for i in range(6)]
        for budget in (1, 10):
            results = []
            for workers in (1, 4):
                agent = LiteratureAgent(self.cfg(f'budget{budget}-workers{workers}', batch_workers=workers,
                    requirements_path=str(path), max_queries=2, max_model_calls=budget, model_cache=False),
                    model=DeterministicParameterModel(), providers=[ParameterProvider()])
                reports = agent.prepare_batch(relations, simulation_config=SELECTION)
                self.assertEqual([r['input']['question_id'] for r in reports], [str(i) for i in range(6)])
                self.assertEqual(len({r['run_id'] for r in reports}), 6)
                for r in reports:
                    self.assertNotIn('SECRET_GOLD', json.dumps(r))
                    self.assertEqual(r, agent.store.get('report', r['run_id']))
                    trace = agent.store.events(r['run_id'])
                    self.assertEqual(trace['state']['model_calls'], r['metrics']['model_calls'])
                    self.assertEqual([e['sequence'] for e in trace['events']], list(range(1, len(trace['events']) + 1)))
                    self.assertEqual(r['metrics']['model_calls'], 1 if budget == 1 else 2)
                    self.assertEqual(r['metrics']['search_rounds'], 1 if budget == 1 else 2)
                    validate_simulator_input(r['simulation_handoff']['simulator_input'])
                    self.assertEqual(r['status'], 'incomplete' if budget == 1 else 'ready')
                results.append([semantic_signature(r) for r in reports])
            self.assertEqual(*results)

    def test_verify_batch_matches_serial_research_results(self):
        claims = [dict(claim='motor vibration', question_id=str(i), conditions=f'fixed {i}') for i in range(4)]
        results = []
        for workers in (1, 4):
            agent = LiteratureAgent(self.cfg(str(workers), batch_workers=workers, model_cache=False),
                                    model=Model(), providers=[Provider()])
            reports = agent.batch(claims)
            self.assertEqual([r['input']['question_id'] for r in reports], [str(i) for i in range(4)])
            results.append([semantic_signature(r) for r in reports])
        self.assertEqual(*results)

    def test_unsupported_relations_keep_order_without_searching_the_unsupported_case(self):
        agent = LiteratureAgent(self.cfg(batch_workers=3))
        relations = [RELATION, dict(RELATION, asset='motor'), dict(RELATION, sensor='vibration')]
        reports = agent.prepare_batch(relations, dry_run=True, simulation_config=SELECTION)
        self.assertEqual([r['status'] for r in reports], ['dry_run', 'unsupported', 'dry_run'])
        self.assertEqual(reports[1]['metrics']['queries'], 0)

    def test_agent_wide_limits_apply_to_direct_requests_and_recover_after_error(self):
        model, provider = CounterModel(), CounterProvider()
        agent = LiteratureAgent(self.cfg(batch_workers=8, max_model_concurrency=2,
                                         max_search_concurrency=2, model_cache=False),
                                model=model, providers=[provider])
        def call_model(i):
            try: return agent.model.generate([dict(content='fail' if i == 0 else str(i))], {})
            except RuntimeError: return None
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(call_model, range(16)))
            search = list(pool.map(lambda i: agent.search('fail' if i == 0 else str(i)), range(16)))
        self.assertEqual(model.activity.calls, 16)
        self.assertEqual(provider.activity.calls, 16)
        self.assertEqual(model.activity.peak, 2)
        self.assertEqual(provider.activity.peak, 2)
        self.assertTrue(search[0]['trace'][0]['error'])

    def test_two_simultaneous_batches_share_global_limits_and_keep_separate_runs(self):
        from benchmarks.strong_scaling import ScriptedProvider
        values, source = fixture_values(RequirementRegistry().rules)
        model, provider = ScriptedModel(values, .02), ScriptedProvider(source, .01)
        agent = LiteratureAgent(self.cfg(batch_workers=4, max_model_concurrency=2,
                                         max_search_concurrency=2, model_cache=False),
                                model=model, providers=[provider])
        batches = [[dict(RELATION, question_id=f'{b}-{i}') for i in range(2)] for b in range(2)]
        with ThreadPoolExecutor(2) as pool:
            output = list(pool.map(lambda relations: agent.prepare_batch(
                relations, simulation_config=SELECTION), batches))
        self.assertEqual(model.activity.calls, 4)
        self.assertLessEqual(model.activity.peak, 2)
        self.assertLessEqual(provider.activity.peak, 2)
        reports = [r for batch in output for r in batch]
        self.assertEqual(len({r['run_id'] for r in reports}), 4)
        self.assertEqual([r['input']['question_id'] for r in reports], ['0-0', '0-1', '1-0', '1-1'])
        self.assertTrue(all(not r['errors'] for r in reports))

    def test_duplicate_model_waiters_do_not_take_global_call_slots(self):
        model = CounterModel()
        agent = LiteratureAgent(self.cfg(max_model_concurrency=1), model=model)
        with ThreadPoolExecutor(8) as pool:
            values = list(pool.map(lambda i: agent.model.generate([dict(content='same')], {}), range(8)))
        self.assertEqual(model.activity.calls, 1)
        self.assertEqual(sum(v.cached for v in values), 7)
        self.assertEqual(sum(v.usage['input_tokens'] for v in values), 7)

    def test_scripted_benchmark_exercises_real_extraction_and_stays_unready(self):
        from benchmarks.strong_scaling import ScriptedProvider
        values, source = fixture_values(RequirementRegistry().rules)
        model = ScriptedModel(values, 0)
        agent = LiteratureAgent(self.cfg(batch_workers=2, model_cache=False), model=model,
                                providers=[ScriptedProvider(source, 0)])
        reports = agent.prepare_batch([RELATION, dict(RELATION, sensor='vibration')], simulation_config=SELECTION)
        self.assertEqual(model.activity.calls, 2)
        for r in reports:
            self.assertFalse(r['errors'])
            self.assertTrue(r['simulation_handoff']['evidence_complete'])
            self.assertFalse(r['simulation_handoff']['ready_to_simulate'])
            self.assertEqual(r['status'], 'needs_review')

    def test_prepare_batch_cli_and_rest_use_server_owned_limits(self):
        from literature_agent.__main__ import main
        base = Path(self.tmp.name)
        config, cases, selection = [base / name for name in ('config.json', 'cases.jsonl', 'selection.json')]
        config.write_text(json.dumps({'data_dir': str(base / 'cli')}))
        cases.write_text('\n'.join(json.dumps(dict(RELATION, question_id=str(i))) for i in range(3)))
        selection.write_text(json.dumps(SELECTION))
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main(['--config', str(config), 'prepare-batch', str(cases), '--dry-run',
                         '--batch-workers', '2', '--simulation-config', str(selection)])
        self.assertEqual(code, 0)
        self.assertEqual([r['input']['question_id'] for r in json.loads(stdout.getvalue())], ['0', '1', '2'])
        agent = LiteratureAgent(self.cfg('rest', batch_workers=2))
        with running_server(create_server(agent, port=0)) as url:
            def post(body):
                return urlopen(Request(url + '/v1/prepare-batch', data=json.dumps(body).encode(),
                                       headers={'Content-Type': 'application/json'}))
            with post(dict(relations=[RELATION, RELATION], dry_run=True, simulation_config=SELECTION)) as response:
                reports = json.load(response)['reports']
                self.assertEqual(len(reports), 2)
                self.assertTrue(all(r['simulation_handoff']['request_valid'] for r in reports))
            with self.assertRaises(HTTPError) as error:
                post(dict(relations=[RELATION], dry_run=True, batch_workers=16))
            self.assertEqual(error.exception.code, 400)

    def test_mcp_batch_tools(self):
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
        except ImportError: self.skipTest('Install optional MCP SDK')
        config = Path(self.tmp.name) / 'mcp.json'
        config.write_text(json.dumps({'data_dir': str(Path(self.tmp.name) / 'mcp'), 'batch_workers': 2}))
        async def check():
            params = StdioServerParameters(command=sys.executable,
                args=['-B', '-m', 'literature_agent', '--config', str(config), 'mcp'], cwd=str(ROOT))
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    for name, arguments in [
                        ('prepare_simulation_batch', dict(relations=[RELATION, RELATION], dry_run=True, simulation_config=SELECTION)),
                        ('verify_claims', dict(claims=['first claim', 'second claim'], dry_run=True))]:
                        result = await session.call_tool(name, arguments)
                        self.assertFalse(result.isError)
                        reports = json.loads(next(c.text for c in result.content if c.type == 'text'))['reports']
                        self.assertEqual(len(reports), 2)
                    self.assertEqual([r['claim'] for r in reports], ['first claim', 'second claim'])
        asyncio.run(check())


if __name__ == '__main__': unittest.main()
