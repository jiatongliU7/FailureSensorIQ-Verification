import copy
import json
from pathlib import Path
import unittest
from workflow.judge import simulation_result

ROOT=Path(__file__).resolve().parents[2]


def fixture():
    spec=json.loads((ROOT/'workflow/op05_unbalance_registered.json').read_text())['simulation']
    reports=[json.loads((ROOT/'pump_simulator/examples/results'/f'case_{n}_OP05.output.json').read_text()) for n in ['healthy','unbalance_L1']]
    return spec,*reports


class RegisteredThresholdTests(unittest.TestCase):
    def test_frozen_formula_uses_actual_x_and_y_inputs(self):
        spec,h,f=fixture();r=simulation_result(spec,h,f)
        x,y=[[(p['outputs']['vibration'][f'housing_{a}_1x_peak']['value']) for p in (h,f)] for a in 'xy']
        expected=.0128+1.42*(.155*sum(x)+.05*sum(b+max(a,b) for a,b in zip(x,y)))
        self.assertEqual(r['threshold'],expected)
        self.assertLess(r['r_lo'],r['r_hi'])
        self.assertEqual(r['detection'],'NOT_DETECTABLE')
        self.assertFalse(r['real_pump_validated']);self.assertEqual(r['verdict'],'INCONCLUSIVE')
        self.assertFalse(r['threshold_evaluation']['physical_validation_added'])
        self.assertIsNone(spec['threshold'])

    def test_missing_orthogonal_error_and_inconsistent_z_block(self):
        for mutate in ('error','z','profile'):
            spec,h,f=fixture()
            if mutate=='error':del f['numerical_gates']['window']['combined_error']['housing_y_1x_peak']
            elif mutate=='z':f['outputs']['vibration']['housing_x_1x_peak']['z_cross_axis_bound']['Z_upper']=999
            else:f['outputs']['vibration']['housing_y_1x_peak']['threshold_profile']='OTHER'
            with self.subTest(mutate=mutate):
                r=simulation_result(spec,h,f)
                self.assertEqual(r['error_code'],'REGISTERED_THRESHOLD_NOT_READY')
                self.assertNotIn('r_lo',r)

    def test_no_override_of_configured_threshold(self):
        spec,h,f=fixture();spec.update(threshold=.001,threshold_source='test')
        self.assertEqual(simulation_result(spec,h,f)['error_code'],'REGISTERED_THRESHOLD_NOT_READY')

    def test_y_uses_other_perpendicular_channel(self):
        spec,h,f=fixture();spec['feature']='vibration.housing_y_1x_peak'
        r=simulation_result(spec,h,f)
        self.assertGreater(r['threshold'],.0128)
        self.assertEqual(r['detection'],'NOT_DETECTABLE')


if __name__=='__main__':unittest.main()
