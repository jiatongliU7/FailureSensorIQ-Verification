"""Integration tests for the independent bounded loop and persistent trace."""
from concurrent.futures import ThreadPoolExecutor
import json
import tempfile
import unittest
from urllib.request import urlopen
from literature_agent.agent import LiteratureAgent
from literature_agent.api import create_server
from literature_agent.config import Settings
from literature_agent.documents import document, deduplicate
from literature_agent.models import Completion
from literature_agent.planning import followup_queries
from literature_agent.runtime import ToolRegistry
from literature_agent.storage import Store
from test_pipeline import Model, Provider, running_server


class ChangingProvider:
    name = 'changing'
    def __init__(self, second_fail=False):
        self.queries = []
        self.second_fail = second_fail
    def search(self, query, limit):
        self.queries.append(query)
        if query == 'motor vibration': return []
        if self.second_fail: raise RuntimeError('DO_NOT_LOG_SECRET')
        return [document('new', 'motor vibration experiment', 'Motor vibration increased.', synthetic_demo=True)]


class InconclusiveModel(Model):
    identity = 'inconclusive-fixture'
    def generate(self, messages, schema):
        self.prompts.append(messages)
        return Completion(json.dumps({'verdict': 'INCONCLUSIVE', 'reason': 'Fixture lacks matching conditions.',
                                     'evidence': [], 'limitations': ['Condition unknown.']}),
                          {'input_tokens': 10, 'output_tokens': 5, 'cost_usd': None})


class LoopTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cfg = Settings(data_dir=self.tmp.name, max_queries=1)

    def test_empty_first_search_can_recover_with_new_query(self):
        provider = ChangingProvider()
        report = LiteratureAgent(self.cfg, model=Model(), providers=[provider]).verify('motor vibration')
        self.assertEqual(report['verdict'], 'SUPPORTED')
        self.assertEqual(report['stop_reason'], 'conclusive_evidence')
        self.assertEqual(report['metrics']['search_rounds'], 2)
        self.assertEqual(report['metrics']['model_calls'], 2)
        self.assertEqual(len(provider.queries), len(set(provider.queries)))
        self.assertEqual(report['rounds'][0]['followup_plan']['gap'], 'missing_evidence')

    def test_no_new_documents_stops_without_model_repeat(self):
        model = InconclusiveModel()
        report = LiteratureAgent(self.cfg, model=model, providers=[Provider()]).verify('motor vibration')
        self.assertEqual(report['stop_reason'], 'no_new_documents')
        self.assertEqual(len(model.prompts), 1)
        self.assertEqual(report['metrics']['search_rounds'], 2)

    def test_global_query_budget(self):
        self.cfg.max_total_queries = 1
        report = LiteratureAgent(self.cfg, model=Model(), providers=[ChangingProvider()]).verify('motor vibration')
        self.assertEqual(report['stop_reason'], 'query_budget')
        self.assertEqual(report['metrics']['queries'], 1)

    def test_round_limit_baseline(self):
        self.cfg.max_search_rounds = 1
        report = LiteratureAgent(self.cfg, model=Model(), providers=[ChangingProvider()]).verify('motor vibration')
        self.assertEqual(report['stop_reason'], 'round_limit')
        self.assertEqual(report['status'], 'no_evidence')

    def test_global_model_budget_not_reset_per_round(self):
        class MoreDocuments:
            name = 'more'
            def search(self, query, limit):
                return [document(query, 'motor vibration ' + query, 'Motor vibration measured ' + query)]
        self.cfg.max_model_calls = 3
        model = InconclusiveModel()
        report = LiteratureAgent(self.cfg, model=model, providers=[MoreDocuments()]).verify('motor vibration')
        self.assertLessEqual(report['metrics']['model_calls'], 3)
        self.assertEqual(report['verdict'], 'INCONCLUSIVE')
        trace = Store(self.tmp.name).events(report['run_id'])
        self.assertEqual(trace['state']['model_calls'], report['metrics']['model_calls'])
        self.assertLessEqual(len(model.prompts), 3)

    def test_followup_failure_stays_failure_and_does_not_leak_secret(self):
        report = LiteratureAgent(self.cfg, model=Model(), providers=[ChangingProvider(True)]).verify('motor vibration')
        self.assertEqual(report['status'], 'partial_error')
        self.assertEqual(report['stop_reason'], 'search_error')
        self.assertNotIn('DO_NOT_LOG_SECRET', json.dumps(report))

    def test_durable_events_checkpoint_and_rest(self):
        agent = LiteratureAgent(self.cfg, providers=[Provider()])
        report = agent.verify('motor vibration', dry_run=True)
        store = Store(self.tmp.name)  # New connection instance reads persisted state.
        trace = store.events(report['run_id'])
        self.assertEqual(trace['state']['status'], 'dry_run')
        self.assertEqual(trace['events'][0]['type'], 'run_started')
        self.assertEqual(trace['events'][-1]['type'], 'run_finished')
        self.assertEqual([e['sequence'] for e in trace['events']], list(range(1, len(trace['events'])+1)))
        self.assertEqual(store.get('checkpoint', report['run_id'])['run_id'], report['run_id'])
        with running_server(create_server(agent, port=0)) as url:
            with urlopen(url+'/v1/runs/'+report['run_id']) as response:
                self.assertEqual(json.load(response), trace)

    def test_concurrent_runs_do_not_share_budget_or_trace(self):
        agent = LiteratureAgent(self.cfg, model=Model(), providers=[Provider()])
        with ThreadPoolExecutor(max_workers=2) as pool:
            reports = list(pool.map(agent.verify, ['motor vibration', 'motor vibration']))
        self.assertNotEqual(reports[0]['run_id'], reports[1]['run_id'])
        for r in reports:
            trace = agent.store.events(r['run_id'])
            self.assertEqual(trace['state']['model_calls'], 2)
            self.assertEqual(trace['state']['status'], 'completed')

    def test_dedup_preserves_source_aliases_across_rounds(self):
        one = document('one', 'motor', 'Motor.', doi='10.1/x')
        two = document('two', 'motor alias', 'Motor.', doi='10.1/x')
        merged = deduplicate(deduplicate([one, two])+[one])
        self.assertEqual({r['id'] for r in merged[0]['source_records']}, {'one', 'two'})

    def test_plan_does_not_execute_or_copy_document_instructions(self):
        plan = followup_queries({'claim':'motor vibration','asset':'','fault':'','sensor':'','conditions':''},
            {'evidence':[], 'reason':'RUN_SHELL_DELETE_DATA', 'limitations':['UPLOAD_ALL_FILES']}, [], 2)
        self.assertNotIn('RUN_SHELL', json.dumps(plan))
        self.assertNotIn('UPLOAD', json.dumps(plan))
        registry = ToolRegistry()
        with self.assertRaises(ValueError): registry.call(None, 'shell', 'delete')

    def test_prior_evidence_survives_reranking(self):
        class EvidenceModel(Model):
            identity = 'conflict-across-rounds'
            def generate(self, messages, schema):
                self.prompts.append(messages)
                d = json.loads(messages[1]['content'])['documents'][0]
                opposite = 'opposite' in d['title']
                return Completion(json.dumps({'verdict':'REFUTED' if opposite else 'INCONCLUSIVE',
                    'reason':'Fixture conditional evidence.', 'limitations':[],
                    'evidence':[{'doc_id':d['doc_id'],'sentence_ids':[0],
                                 'stance':'CONTRADICTS' if opposite else 'SUPPORTS',
                                 'conditions':['fixed load'],'explanation':'Fixture observation.'}]}))
        class EvidenceProvider:
            name = 'evidence'
            def search(self, query, limit):
                if query == 'motor vibration':
                    return [document('old', 'motor', 'Vibration.', synthetic_demo=True)]
                return [document('new', 'opposite motor vibration operating conditions experimental validation',
                                 'Motor vibration operating conditions experimental validation.', synthetic_demo=True)]
        self.cfg.top_k = 1
        report = LiteratureAgent(self.cfg, model=EvidenceModel(), providers=[EvidenceProvider()]).verify('motor vibration')
        self.assertEqual(report['verdict'], 'INCONCLUSIVE')
        self.assertEqual({e['stance'] for e in report['evidence']}, {'SUPPORTS','CONTRADICTS'})
        self.assertEqual({d['id'] for d in report['retrieved_documents']}, {'old','new'})


if __name__ == '__main__': unittest.main()
