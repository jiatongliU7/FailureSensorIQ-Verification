import unittest

from literature_agent.agent import normalize_claim
from literature_agent.convert_claims import convert_records


class ConvertClaimsTests(unittest.TestCase):
    def setUp(self):
        self.forward = {
            'asset_class': 'electric motor',
            'failure_mode': 'rotor windings fault',
            'question': 'relevant_sensors_for_failure_mode',
            'mc_targets': {'voltage': 0, 'current': 1, 'vibration': 1},
        }
        self.reverse = {
            'asset_class': 'electric motor',
            'sensor': 'current',
            'question': 'relevant_failure_modes_for_sensor',
            'mc_targets': {'unbalance': 0, 'rotor windings fault': 1},
        }

    def test_expand_selected_targets_and_deduplicate_both_directions(self):
        claims = convert_records([self.forward, self.reverse, self.forward])
        self.assertEqual(len(claims), 2)
        self.assertEqual([c['sensor'] for c in claims], ['current', 'vibration'])
        self.assertEqual(claims[0]['claim'],
                         'For the asset type "electric motor", measurements of "current" '
                         'can provide diagnostic information about "rotor windings fault".')
        for claim in claims:
            self.assertEqual(claim['conditions'], '')
            self.assertEqual(normalize_claim(claim), claim)
            self.assertNotIn('gold', claim)

    def test_reverse_direction_preserves_fields_and_claim_id(self):
        claim = convert_records([self.forward])[0]
        reverse = convert_records([self.reverse])[0]
        self.assertEqual(claim, reverse)
        self.assertEqual((reverse['asset'], reverse['fault'], reverse['sensor']),
                         ('electric motor', 'rotor windings fault', 'current'))

    def test_negative_tasks_are_rejected_instead_of_asserting_relevance(self):
        for record, task in ((self.forward, 'irrelevant_sensors_for_failure_mode'),
                             (self.reverse, 'irrelevant_failure_modes_for_sensor')):
            with self.subTest(task=task):
                with self.assertRaisesRegex(ValueError, 'only positive'):
                    convert_records([dict(record, question=task)])


if __name__ == '__main__':
    unittest.main()
