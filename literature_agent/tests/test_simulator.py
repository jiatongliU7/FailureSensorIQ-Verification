"""Real main contract compatibility, separate from mocked literature quality."""
import asyncio
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

from literature_agent.agent import LiteratureAgent
from literature_agent.config import Settings
from literature_agent.documents import document
from literature_agent.requirements import RequirementRegistry, check_parameters
from literature_agent.simulator import (
    adapt_simulation, check_selection, contract, export_simulator_input, input_schema,
    validate_simulator_input,
)


RELATION = dict(asset='pump', fault='bearing wear', sensor='temperature')
SELECTION = dict(severity=3, op=5, ambient_C=25, scenario_id='NOM')
ROOT = Path(__file__).resolve().parents[1]


class SimulatorContractTests(unittest.TestCase):
    def test_snapshot_matches_main_sources_and_all_registered_rows(self):
        repo = ROOT.parent
        if not (repo / 'pump_simulator').exists(): self.skipTest('Source checkout required for main drift check')
        for name, expected in contract()['source_files'].items():
            self.assertEqual(hashlib.sha256((repo / name).read_bytes()).hexdigest(), expected, name)
        self.assertEqual(input_schema(), json.loads((repo / 'pump_simulator/config/input.schema.json').read_text()))
        scenarios = json.loads((repo / 'pump_simulator/protocol/V8-S1-v1.3/parameter_scenarios_45.json').read_text())
        self.assertEqual(contract()['scenarios'], [s['id'] for s in scenarios['scenarios']])

    def test_public_requirements_are_native_and_literature_list_is_separate(self):
        a = RequirementRegistry().plan(RELATION)
        b = RequirementRegistry().plan(dict(RELATION, sensor='vibration'))
        names = {x['id'] for x in a['required_inputs'] if x['required']}
        self.assertEqual(names, {'schema_version', 'operation', 'run_id', 'fault_type', 'severity', 'variant', 'op', 'ambient_C'})
        self.assertEqual(a['contract']['model_revision'], 'V8-CASE-v2.0')
        self.assertEqual(a['missing'], ['severity', 'op', 'ambient_C', 'scenario_id'])
        self.assertNotEqual(a['evidence_plan']['missing'], b['evidence_plan']['missing'])
        self.assertEqual(a['missing'], b['missing'])
        self.assertEqual(a, RequirementRegistry().plan(RELATION))

    def test_all_80_relations_export_requests_accepted_by_actual_schema(self):
        try:
            from jsonschema import Draft202012Validator
        except ImportError: self.skipTest('Install jsonschema for independent main-schema validation')
        validator = Draft202012Validator(input_schema())
        for fault in contract()['faults']:
            for sensor in contract()['sensor_order']:
                relation = dict(asset='pump', fault=fault, sensor=sensor)
                h = adapt_simulation(relation, {}, dict(SELECTION, variant='primary'), run_id='contract_test')
                self.assertTrue(h['request_valid'], (fault, sensor))
                validator.validate(h['simulator_input'])
                self.assertNotIn('sensor', h['simulator_input'])
                self.assertNotIn('parameters', h['simulator_input'])
                self.assertFalse(h['ready_to_simulate'])

    def test_schema_rejects_incompatible_fields_and_variants(self):
        base = adapt_simulation(RELATION, {}, SELECTION)['simulator_input']
        changes = [dict(op='OP05'), dict(op=0), dict(op=True), dict(severity=1.5),
                   dict(severity=True), dict(ambient_C=20), dict(ambient_C=float('nan')),
                   dict(variant='wear_ring'), dict(scenario_id='OA01'), dict(run_id='../escape'),
                   dict(run_id='safe\n'), dict(fluid_density=1000), dict(operation='coast'),
                   dict(schema_version='2.0')]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_simulator_input(base | change)
        healthy = base | dict(fault_type='healthy', severity=0)
        self.assertEqual(validate_simulator_input(healthy), healthy)
        with self.assertRaises(ValueError): validate_simulator_input(healthy | dict(severity=1))

    def test_missing_selections_and_ambiguous_variants_are_never_defaulted(self):
        h = adapt_simulation(RELATION, {})
        self.assertIsNone(h['simulator_input'])
        self.assertEqual(h['missing'], ['severity', 'op', 'ambient_C', 'scenario_id'])
        for fault in ('damaged seals', 'misalignment'):
            h = adapt_simulation(dict(RELATION, fault=fault), {}, SELECTION)
            self.assertIn('variant', h['missing'])
        h = adapt_simulation(RELATION, {}, {k: v for k, v in SELECTION.items() if k != 'scenario_id'})
        self.assertEqual(h['missing'], ['scenario_id'])
        self.assertNotIn('scenario_id', h['request_template'])

    def test_execution_selection_cannot_override_fault_or_supply_physical_values(self):
        for change in (dict(fault_type='unbalance'), dict(fluid_density=1000),
                       dict(severity=2.4), dict(op=4.9), dict(ambient_C=24.999)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_selection(RELATION, SELECTION | change)

    def test_physical_evidence_cannot_be_silently_rounded_or_exported_as_overrides(self):
        evidence = dict(parameters={'speed_command': 2900, 'ambient_temperature': 24.9, 'bearing_clearance': 1e-5},
                        inputs_complete=True, evidence_ready=True, blockers=[])
        h = adapt_simulation(RELATION, evidence)
        self.assertIsNone(h['simulator_input'])
        h = adapt_simulation(RELATION, evidence, SELECTION)
        self.assertTrue(h['ready_to_simulate'])
        self.assertEqual(h['simulator_input']['ambient_C'], 25)
        self.assertEqual(h['parameters'], evidence['parameters'])
        self.assertNotIn('speed_command', h['simulator_input'])

    def test_unknown_relation_cannot_export_even_with_all_coordinates(self):
        for change in (dict(asset='motor'), dict(fault='cavitation'), dict(sensor='invented')):
            h = adapt_simulation(RELATION | change, {}, SELECTION)
            self.assertFalse(h['request_valid'])
            self.assertIsNone(h['simulator_input'])

    def test_observation_matches_actual_main_example_output(self):
        repo = ROOT.parent
        p = repo / 'pump_simulator/examples/results/case_unbalance_L1_OP05.output.json'
        if not p.exists(): self.skipTest('Source checkout required')
        response = json.loads(p.read_text())
        registered = {x['claim_id']: x for x in json.loads((repo / 'pump_simulator/config/case_path_map80.json').read_text())}
        for sensor in contract()['sensor_order']:
            h = adapt_simulation(dict(RELATION, fault='unbalance', sensor=sensor), {}, SELECTION)
            observation = h['observation']
            value = response
            for key in observation['output_path'].split('.'): value = value[key]
            self.assertEqual(value['unit'], observation['unit'])
            # Published example summaries omit relation_features; verify the
            # identity against the actual registered main mapping instead.
            self.assertIn(observation['claim_id'], registered)
            self.assertEqual(observation['relation_feature_path'],
                             'relation_features.' + observation['claim_id'] + '.feature')

    def test_export_uses_explicit_choices_and_revalidates_edited_reports(self):
        h = adapt_simulation(RELATION, {}, SELECTION)
        report = {'input': RELATION, 'simulation_handoff': h}
        request = export_simulator_input(report)
        self.assertEqual(request['fault_type'], 'bearing_wear')
        self.assertNotEqual(request['run_id'], h['simulator_input']['run_id'])
        forged = deepcopy(report)
        forged['simulation_handoff']['request_template']['op'] = 'OP05'
        with self.assertRaises(ValueError): export_simulator_input(forged)
        plan = RequirementRegistry().plan(RELATION)
        with self.assertRaises(ValueError): export_simulator_input(plan)
        self.assertEqual(export_simulator_input(plan, SELECTION)['op'], 5)


class QuantityUnitTests(unittest.TestCase):
    def test_cited_number_with_wrong_unit_is_rejected(self):
        plan = dict(required_inputs=[dict(id='clearance', type='number', unit='m')],
                    blockers=[], contract=dict(status='confirmed'))
        item = dict(field_id='clearance', value=5, unit='m', doc_id='data', sentence_ids=[0],
                    scenario='same rig', conditions='same test', applicability='matching')
        source = document('data', 'experiment', 'The bearing clearance was 5 mm.')
        bad = check_parameters(plan, [item], [source])
        self.assertEqual(bad['invalid'][0]['reason'], 'quantity_unit_not_in_quotes')
        self.assertIsNone(bad['parameters']['clearance'])
        good = check_parameters(plan, [item | dict(unit='mm')], [source])
        self.assertEqual(good['parameters']['clearance'], .005)


class PreparationInterfaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.agent = LiteratureAgent(Settings(data_dir=self.tmp.name))

    def test_dry_run_can_carry_native_request_without_claiming_complete_evidence(self):
        report = self.agent.prepare_simulation(RELATION, dry_run=True, simulation_config=SELECTION)
        h = report['simulation_handoff']
        self.assertEqual(report['status'], 'dry_run')
        self.assertTrue(h['request_valid'])
        self.assertFalse(h['ready_to_simulate'])
        self.assertFalse(h['evidence_complete'])
        self.assertTrue(h['missing_evidence'])
        self.assertEqual(h['simulator_input']['schema_version'], '3.0')
        self.assertEqual(report['metrics']['model_calls'], 0)

    def test_bad_selection_rejected_before_search_or_model(self):
        def unexpected(*args, **kwargs): self.fail('Invalid selection triggered retrieval')
        self.agent.requirement_registry.plan(RELATION)
        self.agent.search_engine.search = unexpected
        with self.assertRaises(ValueError):
            self.agent.prepare_simulation(RELATION, simulation_config=SELECTION | dict(op='OP05'))

    def test_offline_cli_exports_native_json_and_refuses_overwrite(self):
        from literature_agent.__main__ import main
        base = Path(self.tmp.name)
        report, config, output = [base / name for name in ('report.json', 'selection.json', 'native.json')]
        report.write_text(json.dumps(self.agent.requirements(RELATION)))
        config.write_text(json.dumps(SELECTION))
        args = ['export-simulation', str(report), '--simulation-config', str(config), '--output', str(output)]
        stdout = io.StringIO()
        with redirect_stdout(stdout): self.assertEqual(main(args), 0)
        native = json.loads(output.read_text())
        self.assertEqual(native, json.loads(stdout.getvalue()))
        validate_simulator_input(native)
        before = output.read_bytes()
        with redirect_stderr(io.StringIO()): self.assertEqual(main(args), 1)
        self.assertEqual(before, output.read_bytes())

    def test_official_mcp_new_prepare_and_export_contract(self):
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
        except ImportError: self.skipTest('Install optional MCP SDK')
        cfg = Path(self.tmp.name) / 'config.json'
        cfg.write_text(json.dumps({'data_dir': str(Path(self.tmp.name) / 'mcp')}))
        async def check():
            params = StdioServerParameters(command=sys.executable,
                args=['-B', '-m', 'literature_agent', '--config', str(cfg), 'mcp'], cwd=str(ROOT))
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool('prepare_simulation', RELATION | dict(dry_run=True, simulation_config=SELECTION))
                    self.assertFalse(result.isError)
                    report = json.loads(next(x.text for x in result.content if x.type == 'text'))
                    self.assertTrue(report['simulation_handoff']['request_valid'])
                    result = await session.call_tool('export_simulation_input', dict(report=report))
                    self.assertFalse(result.isError)
                    data = json.loads(next(x.text for x in result.content if x.type == 'text'))
                    validate_simulator_input(data['simulator_input'])
        asyncio.run(check())


if __name__ == '__main__': unittest.main()
