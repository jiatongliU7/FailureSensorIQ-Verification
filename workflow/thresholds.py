"""The frozen ACC_ORD operator, conditional on its registered instrument/Z assumptions."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

REGISTRY = Path(__file__).resolve().parents[1] / 'pump_simulator/protocol/V8-S1-v1.3/paired_thresholds.json'
FORMULA = 'T=0.0128+1.42×(0.155×(R_h+R_f)+0.05×(Rperp_h+Rperp_f)) m/s²'
POLICY = 'registered_ACC_ORD'


def resolve(spec, healthy, fault, error_reader):
    if spec.get('threshold_policy', 'configured') != POLICY:
        return spec, None
    if any(spec.get(k) is not None for k in ('threshold', 'threshold_source', 'threshold_numerical_bounds')):
        raise ValueError('Registered formula cannot override configured threshold fields')
    name = spec['feature']
    if name not in {f'vibration.housing_{a}_{k}x_peak' for a in 'xy' for k in (1, 2)} or spec['unit'] != 'm/s2':
        raise ValueError('Registered ACC_ORD supports native housing X/Y 1x/2x peaks only')
    raw = REGISTRY.read_bytes()
    profile = json.loads(raw)['ACC_ORD']
    if profile.get('formula') != FORMULA or profile.get('protocol_frozen') is not True:
        raise ValueError('Frozen ACC_ORD registry does not match the implemented formula')
    axis = name.split('_')[1]
    order = name.split('_')[2]
    names = [f'housing_{a}_{order}_peak' for a in 'xy']
    samples, errors = [], []
    for report in (healthy, fault):
        values, ee = [], []
        for key in names:
            leaf = report['outputs']['vibration'][key]
            error = error_reader(report, key)
            if (leaf.get('threshold_profile') != 'ACC_ORD' or leaf.get('unit') != 'm/s2'
                    or leaf.get('measurement_point') != spec['measurement_point']
                    or not all(leaf.get(k) is True for k in ('path_implemented', 'in_valid_range', 'formal_relation_feature_ready'))
                    or leaf.get('numerical_state') != 'PASS' or leaf.get('value_kind') == 'input_echo'
                    or type(leaf.get('value')) not in (int, float) or not math.isfinite(leaf['value'])
                    or error is None):
                raise ValueError('Both orthogonal order features and their qualified errors are required')
            values.append(abs(leaf['value']));ee.append(error)
        # Match the existing design bound; no unmodeled Z value is treated as a sensor reading.
        for key in names:
            bound = report['outputs']['vibration'][key].get('z_cross_axis_bound', {})
            expected = dict(Z_upper=max(values), Rperp_x=values[1]+max(values), Rperp_y=values[0]+max(values))
            if bound.get('value_kind') != 'design_assumption' or bound.get('unit') != 'm/s2' or any(
                    type(bound.get(k)) not in (int, float) or not math.isclose(bound[k], v, rel_tol=2e-14, abs_tol=0)
                    for k,v in expected.items()):
                raise ValueError('An explicit, consistent registered Z design bound is required')
        samples.append(values);errors.append(ee)
    i = 0 if axis == 'x' else 1
    def evaluate(values):
        primary = sum(v[i] for v in values)
        perpendicular = sum(v[1-i] + max(v) for v in values)
        return .0128 + 1.42 * (.155 * primary + .05 * perpendicular)
    lower = [[max(0, v-e) for v,e in zip(vv,ee)] for vv,ee in zip(samples,errors)]
    upper = [[v+e for v,e in zip(vv,ee)] for vv,ee in zip(samples,errors)]
    resolved = deepcopy(spec)
    resolved.update(threshold=evaluate(samples), threshold_numerical_bounds=[evaluate(lower),evaluate(upper)],
                    threshold_source='protocol/V8-S1-v1.3/paired_thresholds.json#ACC_ORD')
    receipt = dict(profile='ACC_ORD', formula=FORMULA, registry_sha256=hashlib.sha256(raw).hexdigest(),
                   readings_xy=samples, absolute_errors_xy=errors,
                   method='Monotone interval propagation through the frozen formula, including max(X,Y) Z bound',
                   assumptions=['Demo instrument/installation assumptions; no calibration certificate',
                                'Z upper bound is a design assumption, not modeled or validated',
                                'Normal operating variability is excluded'], physical_validation_added=False)
    return resolved, receipt
