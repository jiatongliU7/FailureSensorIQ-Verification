"""Real archived values; mutations exercise rejection only, never scientific validation."""
import json
from pathlib import Path
import unittest
from workflow.judge import simulation_result
from workflow.sensor_labels import LEGACY

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / 'fixtures'


def fixture():
    spec = json.loads((ROOT / 'workflow/op05_unbalance_archive.json').read_text())['simulation']
    return spec, *[json.loads((FIXTURES / f'mcp-{n}.json').read_text()) for n in ('healthy', 'fault')]


class ArchiveTests(unittest.TestCase):
    def test_real_pair_matches_stored_interval_without_promoting_physical_validation(self):
        spec, healthy, fault = fixture()
        result = simulation_result(spec, healthy, fault)
        stored = fault['case']['vibration']['measurements'][0]
        self.assertEqual(result['detection'], 'NOT_DETECTABLE')
        self.assertEqual(result['model_verdict'], 'INCONCLUSIVE')
        self.assertEqual(result['verdict'], 'INCONCLUSIVE')
        self.assertEqual(result['source'], 'archive_lookup')
        self.assertFalse(result['simulation_executed'])
        self.assertFalse(result['real_pump_validated'])
        self.assertEqual([result['r_lo'], result['r_hi']], stored['numerical_r_bounds'])
        self.assertIsNone(spec['threshold'])
        self.assertIn('L1/L2', str(result['provenance']['warnings']))

    def test_configured_threshold_uses_actual_values_and_errors(self):
        spec, h, f = fixture()
        spec.update(threshold_policy='configured', threshold=.001, threshold_source='test only')
        result = simulation_result(spec, h, f)
        self.assertEqual(result['detection'], 'DETECTABLE')
        self.assertEqual(result['model_verdict'], 'SUPPORTED')
        self.assertEqual(result['verdict'], 'INCONCLUSIVE')
        self.assertEqual(result['threshold_source'], 'test only')

    def test_missing_target_does_not_substitute_another_axis(self):
        spec, h, f = fixture()
        spec['feature'] = 'vibration.housing_x_1x_peak'
        self.assertEqual(simulation_result(spec, h, f)['error_code'], 'MISSING_FEATURE')

    def test_interpolated_partial_and_cancelled_inputs_cannot_vote(self):
        for field, value in [('source', 'interpolation'), ('status', 'PARTIAL'), ('status', 'CANCELLED'), ('simulation_executed', True)]:
            spec, h, f = fixture();f[field] = value
            with self.subTest(field=field, value=value):
                self.assertEqual(simulation_result(spec, h, f)['qualification_status'], 'REJECTED')

    def test_mismatched_pair_and_provenance_rejected(self):
        for field, value in [('healthy_id', 'other'), ('model_version', 'other'), ('source_code_sha256', 'other'), ('op', 'OP06'), ('severity', 3), ('variant', 'wear_ring')]:
            spec, h, f = fixture();f['case'][field] = value
            with self.subTest(field=field):
                self.assertEqual(simulation_result(spec, h, f)['qualification_status'], 'REJECTED')

    def test_incompatible_or_unqualified_measurements_rejected(self):
        for field, value in [('healthy_value', 999), ('unit', 'g'), ('measurement_point', 'shaft'),
                             ('healthy_numerical_error', 0), ('feature_numerical_error', None),
                             ('feature_numerical_error', -1), ('component_eligible', False),
                             ('formal_feature_ready', False), ('component_numerical_state', 'FAIL'),
                             ('numerical_budget', 0), ('value_kind', 'input_echo')]:
            spec, h, f = fixture();f['case']['vibration']['measurements'][0][field] = value
            with self.subTest(field=field):
                self.assertEqual(simulation_result(spec, h, f)['qualification_status'], 'REJECTED')

    def test_english_labels_match_legacy_archive(self):
        spec, h, f = fixture()
        expected = simulation_result(spec, h, f)
        self.assertEqual(expected['qualification_status'], 'QUALIFIED')
        for coverage in ('DIRECT_OUTPUT', 'DERIVABLE_OUTPUT'):
            for status, label in [('CONNECTED', coverage), (LEGACY['CONNECTED'], LEGACY[coverage])]:
                with self.subTest(status=status, coverage=label):
                    for report in (h, f):
                        report['case']['vibration'].update(path_status=status, coverage=label)
                    self.assertEqual(simulation_result(spec, h, f), expected)

    def test_proxy_and_unqualified_sensor_rejected(self):
        for field, value in [('coverage', 'MECHANISM_PROXY'), ('path_status', 'NOT_IMPLEMENTED'), ('eligible', False), ('numerical_state', 'FAIL')]:
            spec, h, f = fixture();f['case']['vibration'][field] = value
            with self.subTest(field=field):
                self.assertEqual(simulation_result(spec, h, f)['qualification_status'], 'REJECTED')

    def test_explicit_threshold_policy_no_implicit_archive_fallback(self):
        spec, h, f = fixture();del spec['threshold_policy']
        self.assertNotIn('r_lo', simulation_result(spec, h, f))
        spec['threshold_policy'] = 'archive';spec['threshold'] = .001
        self.assertEqual(simulation_result(spec, h, f)['error_code'], 'AMBIGUOUS_THRESHOLD')

    def test_threshold_boundary_stays_inconclusive(self):
        spec, h, f = fixture()
        spec.update(threshold_policy='configured', threshold=f['case']['vibration']['measurements'][0]['signed_delta'], threshold_source='boundary test')
        self.assertEqual(simulation_result(spec, h, f)['detection'], 'INCONCLUSIVE')

    def test_archive_flags_alone_cannot_claim_intended_use_validation(self):
        spec, h, f = fixture();spec.update(threshold_policy='configured', threshold=.001, threshold_source='test')
        for r in (h, f):r['case']['real_pump_validated'] = True
        self.assertEqual(simulation_result(spec, h, f)['verdict'], 'INCONCLUSIVE')

    def test_duplicate_feature_and_missing_bounds_rejected(self):
        spec, h, f = fixture();g=f['case']['vibration'];g['measurements'] *= 2
        self.assertEqual(simulation_result(spec,h,f)['error_code'],'MISSING_FEATURE')
        spec,h,f=fixture();f['case']['vibration']['measurements'][0]['threshold_numerical_bounds']=None
        self.assertEqual(simulation_result(spec,h,f)['error_code'],'MISSING_THRESHOLD')


if __name__ == '__main__':
    unittest.main()
