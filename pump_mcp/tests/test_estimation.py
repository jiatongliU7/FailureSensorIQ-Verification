import json,unittest
from unittest.mock import patch
from jsonschema import ValidationError
from pump_mcp.lookup import Archive,output_validator

class TierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=Archive()
        cls.v=output_validator('case_output')

    def get(self,**kwargs):
        q=dict(fault_type='unbalance',op='OP05',severity=1.5,ambient_C=25,experiment='steady',sensors=['vibration'])
        if 'severity_ratio' in kwargs:q.pop('severity')
        if 'synchronous_setting_rad_s' in kwargs:q.pop('op')
        r=self.a.call('get_sensor_response',{**q,**kwargs})
        self.v.validate(r)
        json.dumps(r,allow_nan=False)
        self.assertFalse(r['simulation_executed'])
        return r

    def test_unrepresentable_json_integer_is_refused(self):
        for field in ("severity", "ambient_C", "severity_ratio"):
            with self.subTest(field=field):
                result = self.get(**{field: 10**500})
                self.assertEqual(result["status"], "OUT_OF_RANGE")
                self.assertIsNone(result["source"])
                self.assertIsNone(result["case"])
                self.assertIsNone(result["estimate"])

    def test_registered_new_levels_never_estimated(self):
        for lv in (1,2):
            with patch('pump_mcp.lookup.estimate',side_effect=AssertionError('unexpected estimation')):
                a=self.get(severity=lv)
            self.assertEqual(a['source'],'lookup')
            self.assertEqual(a['case']['batch'],'V1.11-SEV-L1L2')
            self.assertFalse(a['case']['vibration']['relation_assessment']['case_in_scope'])
            self.assertEqual(a,self.get(severity_ratio=self.a.grid['levels']['unbalance'][lv-1],synchronous_setting_rad_s=270,K_total=130000))

    def test_midpoint_in_physical_unbalance_coordinates(self):
        a,b=[self.get(severity=lv)['case']['vibration']['measurements'][0]['signed_delta'] for lv in (1,2)]
        r=self.get()
        self.assertEqual((r['source'],r['status']),('interpolation','ESTIMATED'))
        self.assertIsNone(r['case'])
        m=r['estimate']['sensors']['vibration']
        self.assertAlmostEqual(m['signed_delta'],(a+b)/2,places=12)
        self.assertEqual(m['unit'],'m/s2')
        for k in ['verdict','r','threshold_main','numerical_r_bounds']:self.assertNotIn(k,m)
        self.assertTrue(r['warnings'])

    def test_temperature_and_operating_midpoints(self):
        u=self.get(severity=3,ambient_C=20)['estimate']['sensors']['vibration']['signed_delta']
        mean=sum(self.get(severity=3,ambient_C=t)['case']['vibration']['measurements'][0]['signed_delta'] for t in [15,25])/2
        self.assertAlmostEqual(u,mean)
        u=self.get(severity=2,synchronous_setting_rad_s=255,K_total=130000)['estimate']['sensors']['vibration']['signed_delta']
        expected=sum(self.get(severity=2,op=op)['case']['vibration']['measurements'][0]['signed_delta'] for op in ['OP02','OP05'])/2
        self.assertAlmostEqual(u,expected)

    def test_outside_joint_domain_and_unknown_temperature(self):
        for kw in [dict(severity=1,ambient_C=15),dict(ambient_C=35),dict(severity_ratio=.01),dict(severity=3.01),dict(ambient_C=38),dict(synchronous_setting_rad_s=310,K_total=130000),dict(synchronous_setting_rad_s=270,K_total=99999)]:
            with self.subTest(**kw):
                r=self.get(**kw)
                self.assertEqual(r['status'],'OUT_OF_RANGE')
                self.assertIsNone(r['source']);self.assertTrue(r['warnings'])

    def test_no_outer_severity_inference(self):
        for arg in (dict(severity=2),dict(severity_ratio=.98),dict(severity=3.1)):
            r=self.get(fault_type='bearing_damage',**arg)
            self.assertEqual(r['status'],'NOT_APPLICABLE')
            self.assertIn('L3',r['warnings'][0])
        self.assertEqual(self.get(fault_type='bearing_damage',severity=3,ambient_C=15)['status'],'CANCELLED')
        self.assertEqual(self.get(fault_type='bearing_damage',severity=3)['source'],'lookup')

    def test_resonance_veto_overrides_severity_and_lookup(self):
        for lv in (1,1.5,3):
            r=self.get(fault_type='mounting_fault',severity=lv,support_modal_gap_percent=19.99)
            self.assertEqual(r['status'],'NOT_APPLICABLE')
            self.assertIsNone(r['case'])
        q=dict(fault_type='mounting_fault',severity=3)
        row=self.get(**q)['case']
        with patch.dict(self.a.grid['reviewed_support_L3_gap_percent'],{row['case_id']:10.}):
            self.assertEqual(self.get(**q,support_modal_gap_percent=90)['status'],'NOT_APPLICABLE')
        self.assertEqual(self.get(fault_type='mounting_fault',severity=2.5)['source'],'interpolation')

    def test_nulls_and_unmodeled_paths(self):
        m=self.get(fault_type='damaged_seals',sensors=['vibration','oil_debris','fluid_leakage'])['estimate']['sensors']
        self.assertIsNone(m['vibration']['signed_delta'])
        self.assertIsNone(m['oil_debris']['signed_delta'])
        self.assertIsInstance(m['fluid_leakage']['signed_delta'],float)
        self.assertEqual(self.get(sensors=['oil_debris'])['status'],'NOT_APPLICABLE')
        self.assertEqual(self.get(experiment='coast')['status'],'NOT_APPLICABLE')

    def test_healthy_identity_never_invents_absolute_or_missing_output(self):
        r=self.get(fault_type='healthy',severity=0,ambient_C=22,sensors=['vibration','oil_leakage'])
        self.assertEqual(r['applicability'],'HEALTHY_IDENTITY_ONLY')
        self.assertEqual(r['estimate']['sensors']['vibration']['signed_delta'],0)
        self.assertIsNone(r['estimate']['sensors']['oil_leakage']['signed_delta'])
        self.assertIsNone(r['case'])

    def test_simulation_alias_is_still_exact_only(self):
        q=dict(fault_type='unbalance',severity=1,op='OP05',ambient_C=15,experiment='steady')
        r=self.a.call('run_simulation',q)
        self.assertEqual(r['status'],'NOT_AVAILABLE')
        self.assertIsNone(r['estimate'])
        with self.assertRaises(ValidationError):self.a.call('run_simulation',{**q,'severity':1.25})

    def test_nonfinite_or_ambiguous_inputs_rejected(self):
        self.assertEqual(self.get(severity=float('nan'))['status'],'OUT_OF_RANGE')
        with self.assertRaises(ValidationError):self.get(synchronous_setting_rad_s=270)
        with self.assertRaises(ValidationError):self.get(op='OP04',synchronous_setting_rad_s=250,K_total=120000)
