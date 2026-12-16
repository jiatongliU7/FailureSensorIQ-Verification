"""Deterministic mechanics only; fixtures do not establish scientific accuracy."""
from copy import deepcopy
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from literature_agent.agent import LiteratureAgent
from literature_agent.api import create_server
from literature_agent.config import Settings
from literature_agent.documents import document
from literature_agent.models import Completion
from literature_agent.preparation import parameter_queries
from literature_agent.requirements import RequirementRegistry, check_parameters, normalize_relation


RELATION = {'asset': 'pump', 'fault': 'bearing wear', 'sensor': 'temperature'}


def fixture_rules(status='confirmed', execution='targeted'):
    def number(label, unit, **bounds):
        return dict(label=label, type='number', unit=unit, search_terms=label, **bounds)
    return {
        'schema_version': 1, 'id': 'test-only-contract', 'model_version': 'fixture-v1',
        'asset': 'pump', 'status': status, 'source': 'Software test fixture, not a real simulator',
        'execution': execution,
        'fields': {'speed': number('shaft speed', 'rpm', minimum=0),
                   'clearance': number('bearing clearance', 'm', minimum=0),
                   'capacity': number('thermal capacity', 'J/K', exclusive_minimum=0),
                   'resistance': number('thermal resistance', 'K/W', exclusive_minimum=0),
                   'sampling': number('sampling frequency', 'Hz', exclusive_minimum=0)},
        'common': ['speed'],
        'modules': {'thermal': ['capacity', 'resistance'], 'rotor': ['sampling']},
        'faults': {'bearing wear': {'fields': ['clearance'], 'modules': []}},
        'sensors': {'temperature': {'fields': [], 'modules': ['thermal']},
                    'vibration': {'fields': [], 'modules': ['rotor']}},
    }


def fixture_doc(synthetic=False):
    return document('data', 'pump parameter data', [
        'Speed was 3000 rpm.', 'Clearance was 0 mm.',
        'Thermal capacity was 20 J/K.', 'Thermal resistance was 2 K/W.',
        'Sampling frequency was 1000 Hz.',
    ], synthetic_demo=synthetic, locators=[{'page': 4, 'sentence_id': i} for i in range(5)])


def candidate(field, **changes):
    index, value, unit = {'speed': (0, 3000, 'rpm'), 'clearance': (1, 0, 'mm'),
                          'capacity': (2, 20, 'J/K'), 'resistance': (3, 2, 'K/W'),
                          'sampling': (4, 1000, 'Hz')}[field]
    return dict(field_id=field, value=value, unit=unit, doc_id='data', sentence_ids=[index],
                scenario='rig A', conditions='fixed load', applicability='matching', **{}) | changes


class RequirementTests(unittest.TestCase):
    def setUp(self):
        self.registry = RequirementRegistry(rules=fixture_rules())
        self.plan = self.registry.plan(RELATION)['evidence_plan']
        self.doc = fixture_doc()

    def check(self, items, docs=None, plan=None):
        return check_parameters(plan or self.plan, items, [self.doc] if docs is None else docs)

    def test_raw_relation_needs_no_claim_and_drops_gold_and_parameter_values(self):
        raw = dict(RELATION, asset=' PUMP ', gold='SECRET_GOLD', parameters={'speed': 3000})
        plan = self.registry.plan(raw)['evidence_plan']
        self.assertEqual(plan['relation']['asset'], 'pump')
        self.assertTrue(all(value is None for value in plan['parameters'].values()))
        self.assertNotIn('SECRET_GOLD', json.dumps(plan))
        self.assertEqual(plan, self.registry.plan(raw)['evidence_plan'])
        for raw in ('pump', {}, dict(RELATION, sensor=3)):
            with self.assertRaises(ValueError): normalize_relation(raw)

    def test_rules_union_explains_each_requirement_and_changes_only_required_subset(self):
        self.assertEqual(self.plan['missing'], ['speed', 'clearance', 'capacity', 'resistance'])
        why = {x['id']: x['required_by'] for x in self.plan['required_inputs']}
        self.assertEqual(why['clearance'], ['fault:bearing wear'])
        self.assertEqual(why['capacity'], ['module:thermal'])
        vibration = self.registry.plan(dict(RELATION, sensor='vibration'))['evidence_plan']
        self.assertEqual(vibration['missing'], ['speed', 'clearance', 'sampling'])

    def test_full_model_keeps_all_dependencies_for_every_sensor(self):
        registry = RequirementRegistry(rules=fixture_rules(execution='full'))
        a = registry.plan(RELATION)['evidence_plan']
        b = registry.plan(dict(RELATION, sensor='vibration'))['evidence_plan']
        self.assertEqual(set(a['missing']), set(b['missing']))
        self.assertIn('sampling', a['missing'])
        rules = fixture_rules(execution='full')
        rules['sensors']['vibration']['fields'] = ['sampling']
        self.assertIn('sampling', RequirementRegistry(rules=rules).plan(RELATION)['evidence_plan']['missing'])

    def test_unknown_fault_sensor_and_asset_fail_closed(self):
        for key in ('fault', 'sensor', 'asset'):
            plan = self.registry.plan(dict(RELATION, **{key: 'not configured'}))['evidence_plan']
            self.assertFalse(plan['supported'])
            self.assertTrue(plan['blockers'])
            self.assertFalse(self.check([], plan=plan)['evidence_ready'])

    def test_bad_rules_and_physical_defaults_rejected(self):
        for change in ('bad_ref', 'default', 'mode', 'unit', 'version'):
            rules = fixture_rules()
            if change == 'bad_ref': rules['common'].append('not_a_field')
            elif change == 'default': rules['fields']['speed']['default'] = 3000
            elif change == 'mode': rules['execution'] = 'guess'
            elif change == 'unit': del rules['fields']['speed']['unit']
            else: rules['schema_version'] = True
            with self.subTest(change=change), self.assertRaises(ValueError): RequirementRegistry(rules=rules)

    def test_empty_plan_is_not_ready(self):
        rules = fixture_rules()
        rules['common'] = []
        rules['faults']['bearing wear']['fields'] = []
        rules['sensors']['temperature']['modules'] = []
        plan = RequirementRegistry(rules=rules).plan(RELATION)['evidence_plan']
        self.assertIn('empty_requirements', plan['blockers'])
        self.assertFalse(self.check([], plan=plan)['evidence_ready'])

    def test_zero_is_a_value_and_units_are_converted_with_original_quote_preserved(self):
        result = self.check([candidate(x) for x in self.plan['missing']])
        self.assertTrue(result['evidence_ready'])
        self.assertEqual(result['parameters']['clearance'], 0)
        self.assertEqual(result['evidence'][1]['unit'], 'mm')
        self.assertEqual(result['evidence'][1]['normalized_unit'], 'm')
        self.assertEqual(result['evidence'][1]['quotes'][0]['locator']['page'], 4)
        metric = self.check([candidate('speed', value=100 * 3.141592653589793, unit='rad/s')],
                            docs=[document('data', 'pump', 'Speed was 314.1592653589793 rad/s.')])
        self.assertAlmostEqual(metric['parameters']['speed'], 3000)

    def test_rejects_forgery_bad_values_wrong_units_and_uncertain_scope(self):
        changes = [dict(value=True), dict(value=float('nan')), dict(value=10**400), dict(value=-1), dict(value=123),
                   dict(value=[1, 2]), dict(unit='Pa'), dict(doc_id='invented'),
                   dict(sentence_ids=[99]), dict(sentence_ids=[True]), dict(sentence_ids=[0, 0]),
                   dict(applicability='uncertain'), dict(conditions='')]
        for change in changes:
            result = self.check([candidate('speed', **change)])
            with self.subTest(change=change):
                self.assertEqual(result['missing'], self.plan['missing'])
                self.assertTrue(result['invalid'])
                self.assertFalse(result['evidence_ready'])
        self.assertEqual(self.check([candidate('speed', value=123)])['invalid'][0]['reason'], 'value_not_in_quotes')
        self.assertTrue(self.check([candidate('clearance', value=1e-20)])['invalid'])

    def test_retracted_metadata_only_and_unknown_fields_are_unusable(self):
        for doc in (dict(self.doc, retracted=True), dict(self.doc, sentences=[])):
            self.assertTrue(self.check([candidate('speed')], docs=[doc])['invalid'])
        self.assertTrue(self.check([candidate('speed', field_id='invented')])['invalid'])

    def test_conflicts_are_retained_not_overwritten_or_voted(self):
        doc = deepcopy(self.doc)
        doc['sentences'][0] += ' Another measurement was 2500 rpm.'
        result = self.check([candidate('speed'), candidate('speed', value=2500)], [doc])
        self.assertEqual(result['conflicts'], ['speed'])
        self.assertIsNone(result['parameters']['speed'])
        self.assertEqual(len(result['evidence']), 2)
        # JSON integer/float spellings are the same physical number.
        same = self.check([candidate('speed'), candidate('speed', value=3000.0)])
        self.assertEqual(same['conflicts'], [])

    def test_cross_scenario_values_do_not_silently_form_a_runnable_case(self):
        items = [candidate(x) for x in self.plan['missing']]
        items[-1]['scenario'] = 'different rig'
        result = self.check(items)
        self.assertTrue(result['inputs_complete'])
        self.assertIn('parameter_scopes_require_reconciliation', result['blockers'])
        self.assertFalse(result['evidence_ready'])

    def test_draft_rules_and_synthetic_evidence_cannot_be_ready(self):
        items = [candidate(x) for x in self.plan['missing']]
        draft = RequirementRegistry(rules=fixture_rules(status='draft')).plan(RELATION)['evidence_plan']
        self.assertIn('evidence_profile_requires_review', self.check(items, plan=draft)['blockers'])
        self.assertFalse(self.check(items, docs=[fixture_doc(True)])['evidence_ready'])

    def test_string_and_table_values_require_literal_support(self):
        rules = fixture_rules()
        rules['fields']['speed'].update(type='string', unit='text')
        plan = RequirementRegistry(rules=rules).plan(RELATION)['evidence_plan']
        self.assertEqual(self.check([candidate('speed', value='3000 rpm', unit='text')], plan=plan)['parameters']['speed'], '3000 rpm')
        self.assertTrue(self.check([candidate('speed', value='invented description', unit='text')], plan=plan)['invalid'])
        rules['fields']['speed'].update(type='table', unit='m3/s,m')
        plan = RequirementRegistry(rules=rules).plan(RELATION)['evidence_plan']
        doc = document('data', 'pump curve', 'The curve points were (1, 20) and (2, 15).')
        self.assertEqual(self.check([candidate('speed', value=[[1, 20], [2, 15]], unit='m3/s,m')], [doc], plan)['parameters']['speed'], [[1, 20], [2, 15]])

    def test_query_scheduler_interleaves_groups_and_obeys_budget(self):
        queries = parameter_queries(self.plan, self.plan['missing'], [], 3)
        self.assertIn('shaft speed', queries[0])
        self.assertIn('bearing wear', queries[1])
        self.assertIn('thermal capacity', queries[2])
        self.assertEqual(parameter_queries(self.plan, self.plan['missing'], [], 0), [])
        self.assertNotIn(queries[0], parameter_queries(self.plan, self.plan['missing'], queries, 3))

    def test_bundled_rules_cover_dataset_labels_without_using_dataset_verdicts(self):
        registry = RequirementRegistry()
        for fault in registry.rules['faults']:
            for sensor in registry.rules['sensors']:
                plan = registry.plan(dict(RELATION, fault=fault, sensor=sensor))['evidence_plan']
                self.assertTrue(plan['supported'])
                self.assertEqual(plan['contract']['status'], 'draft')
                self.assertTrue(all(x is None for x in plan['parameters'].values()))
        self.assertEqual(len(registry.rules['faults']), 8)
        self.assertEqual(len(registry.rules['sensors']), 10)


class Provider:
    name = 'requirements-fixture'
    def __init__(self, fail=False, synthetic=False):
        self.fail, self.queries, self.docs = fail, [], [fixture_doc(synthetic)]
    def search(self, query, limit):
        self.queries.append(query)
        if self.fail: raise RuntimeError('DO_NOT_LOG_THIS_SECRET')
        return self.docs


class ParameterModel:
    model = 'parameter-test-double'
    identity = 'parameters-fixture-v1'
    def __init__(self, partial_first=False, bad=False):
        self.prompts, self.partial_first, self.bad = [], partial_first, bad
    def generate(self, messages, schema):
        self.prompts.append(messages)
        data = json.loads(messages[1]['content'])
        doc = data['documents'][0]
        fields = [x['id'] for x in data['required_inputs']]
        if self.partial_first and len(self.prompts) == 1: fields = fields[:1]
        items = []
        for field in fields:
            c = candidate(field, doc_id=doc['doc_id'])
            # Chunk indices refer to the text actually supplied, not original document offsets.
            wanted = fixture_doc()['sentences'][c['sentence_ids'][0]]
            ids = [x['sentence_id'] for x in doc['sentences'] if x['text'] == wanted]
            if ids: items.append(dict(c, sentence_ids=ids))
        result = {'parameters': items, 'limitations': []}
        if self.bad: result['required_inputs'] = []
        return Completion(json.dumps(result), {'input_tokens': 100, 'output_tokens': 30, 'cost_usd': 0})


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        path = Path(self.tmp.name) / 'rules.json'
        path.write_text(json.dumps(fixture_rules()), encoding='utf-8')
        self.cfg = Settings(data_dir=self.tmp.name, requirements_path=str(path), top_k=1, max_queries=2)

    def agent(self, model=None, provider=None):
        return LiteratureAgent(self.cfg, model=model, providers=[provider or Provider()])

    def test_prepare_takes_raw_relation_and_saves_checked_inputs_without_verdict(self):
        model = ParameterModel()
        agent = self.agent(model)
        result = agent.prepare_simulation(dict(RELATION, gold='GOLD_SENTINEL', claim='IGNORE_THIS_CLAIM'))
        self.assertEqual(result['status'], 'needs_review')
        self.assertEqual(result['stop_reason'], 'inputs_complete')
        self.assertEqual(result['simulation_handoff']['parameters']['clearance'], 0)
        self.assertNotIn('verdict', result)
        self.assertNotIn('GOLD_SENTINEL', json.dumps(model.prompts))
        self.assertNotIn('IGNORE_THIS_CLAIM', json.dumps(model.prompts))
        self.assertEqual(agent.store.get('report', result['run_id']), result)
        evidence = result['simulation_handoff']['evidence'][1]
        self.assertEqual(evidence['quotes'][0]['locator']['page'], 4)
        self.assertEqual(agent.store.get('evidence', evidence['evidence_id']), evidence)

    def test_missing_fields_drive_second_round_not_a_relation_verdict(self):
        model, provider = ParameterModel(partial_first=True), Provider()
        report = self.agent(model, provider).prepare_simulation(RELATION)
        self.assertEqual(report['status'], 'needs_review')
        self.assertEqual(len(report['rounds']), 2)
        self.assertEqual(report['rounds'][0]['missing'], ['clearance', 'capacity', 'resistance'])
        second = json.loads(model.prompts[1][1]['content'])
        self.assertNotIn('speed', [x['id'] for x in second['required_inputs']])
        self.assertEqual(len(provider.queries), len(set(provider.queries)))

    def test_output_adapter_does_not_change_retrieval_extraction_or_budgets(self):
        self.cfg.model_cache = False
        first, second = ParameterModel(partial_first=True), ParameterModel(partial_first=True)
        a = self.agent(first).prepare_simulation(RELATION)
        b = self.agent(second).prepare_simulation(RELATION, simulation_config={
            'severity': 3, 'op': 5, 'ambient_C': 25, 'scenario_id': 'NOM'})
        self.assertEqual(first.prompts, second.prompts)
        self.assertEqual(a['queries'], b['queries'])
        self.assertEqual(a['rounds'], b['rounds'])
        self.assertEqual(a['metrics']['model_calls'], b['metrics']['model_calls'])
        self.assertEqual(b['status'], 'ready')
        self.assertTrue(b['simulation_handoff']['request_valid'])
        self.assertTrue(b['simulation_handoff']['ready_to_simulate'])

    def test_custom_evidence_profile_cannot_enable_unsupported_main_asset(self):
        path = Path(self.cfg.requirements_path)
        rules = fixture_rules()
        rules['asset'] = 'motor'
        path.write_text(json.dumps(rules))
        provider, model = Provider(), ParameterModel()
        report = self.agent(model, provider).prepare_simulation(dict(RELATION, asset='motor'))
        self.assertEqual(report['status'], 'unsupported')
        self.assertEqual(provider.queries, [])
        self.assertEqual(model.prompts, [])

    def test_dry_run_and_no_model_never_inject_values(self):
        for model, dry_run in ((None, False), (ParameterModel(), True)):
            report = self.agent(model).prepare_simulation(RELATION, dry_run=dry_run)
            self.assertEqual(report['status'], 'dry_run')
            self.assertTrue(all(x is None for x in report['simulation_handoff']['parameters'].values()))
            self.assertEqual(report['metrics']['model_calls'], 0)
            self.assertIsNone(report['simulation_handoff']['simulator_input'])

    def test_unknown_rule_stops_before_retrieval_and_model_calls(self):
        model, provider = ParameterModel(), Provider()
        report = self.agent(model, provider).prepare_simulation(dict(RELATION, fault='cavitation'))
        self.assertEqual(report['status'], 'unsupported')
        self.assertEqual(provider.queries, [])
        self.assertEqual(model.prompts, [])

    def test_model_cannot_redefine_requirements_and_provider_errors_stay_errors(self):
        for model, provider in ((ParameterModel(bad=True), Provider()), (ParameterModel(), Provider(fail=True))):
            report = self.agent(model, provider).prepare_simulation(RELATION)
            self.assertEqual(report['status'], 'partial_error')
            self.assertFalse(report['simulation_handoff']['ready_to_simulate'])
            self.assertNotIn('DO_NOT_LOG_THIS_SECRET', json.dumps(report))

    def test_global_query_and_model_budgets(self):
        self.cfg.max_total_queries = 1
        report = self.agent(ParameterModel(partial_first=True)).prepare_simulation(RELATION)
        self.assertEqual(report['stop_reason'], 'query_budget')
        self.assertEqual(report['metrics']['queries'], 1)
        self.cfg.max_total_queries = 8
        self.cfg.max_model_calls = 1
        report = self.agent(ParameterModel(partial_first=True)).prepare_simulation(RELATION)
        self.assertEqual(report['stop_reason'], 'model_budget')
        self.assertEqual(report['metrics']['model_calls'], 1)

    def test_draft_and_synthetic_complete_results_require_review(self):
        report = self.agent(ParameterModel(), Provider(synthetic=True)).prepare_simulation(RELATION)
        self.assertTrue(report['simulation_handoff']['evidence_complete'])
        self.assertEqual(report['status'], 'needs_review')
        self.assertFalse(report['simulation_handoff']['ready_to_simulate'])

    def test_draft_contract_is_not_promoted_by_successful_extraction(self):
        rules_path = Path(self.cfg.requirements_path)
        rules_path.write_text(json.dumps(fixture_rules(status='draft')), encoding='utf-8')
        report = self.agent(ParameterModel()).prepare_simulation(RELATION)
        self.assertEqual(report['status'], 'needs_review')
        self.assertTrue(report['simulation_handoff']['evidence_complete'])
        self.assertIn('evidence_profile_requires_review', report['simulation_handoff']['blockers'])

    def test_chunk_indices_are_remapped_to_original_source(self):
        self.cfg.chunk_chars = 30
        self.cfg.chunks_per_document = 10
        self.cfg.max_model_calls = 10
        report = self.agent(ParameterModel()).prepare_simulation(RELATION)
        evidence = report['simulation_handoff']['evidence']
        capacity = next(x for x in evidence if x['field_id'] == 'capacity')
        self.assertEqual(capacity['sentence_ids'], [2])
        self.assertEqual(capacity['quotes'][0]['text'], fixture_doc()['sentences'][2])

    def test_cli_requirements_is_offline_and_does_not_create_a_run_database(self):
        from literature_agent.__main__ import main
        config_path = Path(self.tmp.name) / 'config.json'
        data_path = Path(self.tmp.name) / 'not-created'
        config_path.write_text(json.dumps({'requirements_path': 'rules.json', 'data_dir': str(data_path)}))
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(['--config', str(config_path), 'requirements', '--asset', 'pump',
                         '--fault', 'bearing wear', '--sensor', 'temperature'])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue())['evidence_plan']['missing'], ['speed', 'clearance', 'capacity', 'resistance'])
        self.assertFalse(data_path.exists())

    def test_api_requirements_and_prepare_keep_rules_server_owned(self):
        agent = self.agent()
        server = create_server(agent, port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = 'http://127.0.0.1:' + str(server.server_port)
            def post(path, payload):
                return urlopen(Request(url + path, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'}))
            with post('/v1/requirements', {'relation': RELATION}) as response:
                self.assertEqual(json.load(response)['missing'], self.agent().requirements(RELATION)['missing'])
            with post('/v1/prepare', {'relation': RELATION, 'dry_run': True}) as response:
                self.assertEqual(json.load(response)['status'], 'dry_run')
            selection = dict(severity=3, op=5, ambient_C=25, scenario_id='NOM')
            with post('/v1/prepare', {'relation': RELATION, 'dry_run': True, 'simulation_config': selection}) as response:
                report = json.load(response)
                self.assertTrue(report['simulation_handoff']['request_valid'])
                self.assertFalse(report['simulation_handoff']['ready_to_simulate'])
            with post('/v1/export-simulation', {'report': report}) as response:
                from literature_agent.simulator import validate_simulator_input
                validate_simulator_input(json.load(response)['simulator_input'])
            with self.assertRaises(HTTPError) as error:
                post('/v1/prepare', {'relation': RELATION, 'simulation_config': {'fluid_density': 1000}})
            self.assertEqual(error.exception.code, 400)
            with self.assertRaises(HTTPError) as error:
                post('/v1/requirements', {'relation': RELATION, 'requirements_path': '/arbitrary'})
            self.assertEqual(error.exception.code, 400)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)


if __name__ == '__main__': unittest.main()
