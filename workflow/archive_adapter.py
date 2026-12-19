"""Read paired archived MCP measurements without inventing native solver receipts."""
from copy import deepcopy
import math

if __package__:
    from .sensor_labels import english_feature, english_label
else:
    from sensor_labels import english_feature, english_label


class ArchiveInputError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def require(ok, code, message):
    if not ok:
        raise ArchiveInputError(code, message)


def measurement(row, sensor, name, spec):
    group = row.get(sensor)
    require(isinstance(group, dict), 'MISSING_SENSOR', f'Archive has no {sensor} records')
    status = english_label(group.get('path_status'))
    coverage = english_label(group.get('coverage'))
    require(status == 'CONNECTED' and coverage in ('DIRECT_OUTPUT', 'DERIVABLE_OUTPUT'),
            'UNQUALIFIED_PATH', 'Archive sensor path is absent or only a mechanism proxy')
    matches = [m for m in group.get('measurements', []) if m.get('feature_key') == name]
    require(len(matches) == 1, 'MISSING_FEATURE', f'Exactly one archived {sensor}.{name} is required; no feature substitution')
    item = matches[0]
    require(item.get('unit') == spec['unit'] and item.get('measurement_point') == spec['measurement_point'],
            'INCOMPATIBLE_MEASUREMENT', 'Archived feature unit or measurement point differs from claim')
    require(item.get('formal_feature_ready') is True and item.get('component_numerical_state') == 'PASS'
            and number(item.get('value')) and number(item.get('feature_numerical_error'))
            and item['feature_numerical_error'] >= 0 and item.get('value_kind') != 'input_echo'
            and not item.get('value_missing_reason') and not item.get('error_missing_reason'),
            'UNQUALIFIED_FEATURE', 'Archived feature lacks a finite value or qualified numerical error')
    return group, item


def same_number(a, b):
    # Only permit floating-point serialization roundoff, never a physical tolerance.
    return number(a) and number(b) and math.isclose(a, b, rel_tol=2e-14, abs_tol=0.0)


def read_pair(spec, healthy, fault):
    rows = []
    for response in (healthy, fault):
        require(isinstance(response, dict) and response.get('source') == 'lookup'
                and response.get('status') == 'FOUND' and response.get('applicability') == 'ARCHIVED'
                and response.get('simulation_executed') is False,
                'NOT_EXACT_ARCHIVE', 'Only exact archived lookups qualify; interpolation, refused and partial responses cannot vote')
        row = response.get('case')
        require(isinstance(row, dict) and row.get('status') == 'COMPLETE' and row.get('run_status') == 'SUCCESS'
                and row.get('experiment') == 'steady' and row.get('numerical_policy') == 'INDEPENDENT_THREE_LEVEL',
                'UNQUALIFIED_CASE', 'A complete steady case with independent numerical qualification is required')
        require(row.get('model_version') == response.get('model_version') and bool(row.get('model_version'))
                and bool(row.get('source_code_sha256')) and bool(row.get('case_id')),
                'MISSING_PROVENANCE', 'Archived model, case identity and code digest must be present and consistent')
        rows.append(row)
    h, f = rows
    require(h.get('fault_type') == 'healthy' and h.get('severity') == 0
            and f.get('fault_type') == spec['fault_type'] and f.get('severity') == spec['severity'],
            'MISMATCHED_PAIR', 'Archived fault or severity differs from the configured pair')
    op = spec.get('op')
    require(type(op) is int and 1 <= op <= 9, 'MISMATCHED_PAIR', 'Claim op must be an integer from 1 to 9')
    for row in rows:
        require(row.get('op') == f'OP{op:02d}' and all(row.get(k) == spec.get(k) and k in spec
                for k in ('ambient_C', 'scenario_id', 'variant')),
                'MISMATCHED_PAIR', 'Archived operating conditions differ from claim')
    require(h['model_version'] == f['model_version'] and h['source_code_sha256'] == f['source_code_sha256']
            and f.get('healthy_id') == h['case_id'] and h.get('healthy_id') == h['case_id'],
            'MISMATCHED_BASELINE', 'Archive references a different healthy case, model or source-code revision')
    sensor, name = spec['feature'].split('.', 1)
    _, hm = measurement(h, sensor, name, spec)
    fg, fm = measurement(f, sensor, name, spec)
    require(fg.get('eligible') is True and fg.get('numerical_state') == 'PASS'
            and fm.get('component_eligible') is True,
            'UNQUALIFIED_FEATURE', 'Fault pair is not eligible under archived numerical qualification')
    delta = fm['value'] - hm['value']
    errors = [hm['feature_numerical_error'], fm['feature_numerical_error']]
    require(same_number(fm.get('healthy_value'), hm['value'])
            and same_number(fm.get('healthy_numerical_error'), errors[0])
            and same_number(fm.get('signed_delta'), delta)
            and same_number(fm.get('delta_numerical_error'), sum(errors)),
            'MISMATCHED_BASELINE', 'Stored baseline, difference or error does not match the selected healthy feature')
    budget = fm.get('numerical_budget')
    require(number(budget) and 0 <= sum(errors) <= budget, 'ERROR_OVER_BUDGET', 'Archived pair error is missing or over budget')
    resolved = deepcopy(spec)
    policy = spec.get('threshold_policy', 'configured')
    require(policy in ('configured', 'archive'), 'INVALID_THRESHOLD_POLICY', 'threshold_policy must be configured or archive')
    if policy == 'archive':
        require(spec.get('threshold') is None and spec.get('threshold_numerical_bounds') is None
                and not spec.get('threshold_source'), 'AMBIGUOUS_THRESHOLD', 'Archive threshold policy cannot override configured threshold fields')
        require(number(fm.get('threshold_main')) and fm['threshold_main'] > 0
                and isinstance(fm.get('threshold_numerical_bounds'), list) and bool(fm.get('threshold_profile')),
                'MISSING_THRESHOLD', 'Archived threshold and its numerical bounds/profile are required')
        resolved.update(threshold=fm['threshold_main'], threshold_numerical_bounds=fm['threshold_numerical_bounds'],
                        threshold_source=f"archive:{f['model_version']}/{f['case_id']}/{spec['feature']}#threshold_main")
    result = {
        'verdict': 'INCONCLUSIVE', 'model_verdict': 'INCONCLUSIVE', 'detection': 'INCONCLUSIVE',
        'run_ids': [r['case_id'] for r in rows], 'feature': spec['feature'], 'unit': spec['unit'],
        'healthy_value': hm['value'], 'fault_value': fm['value'], 'delta': delta,
        'relative_change': delta / abs(hm['value']) if hm['value'] else None,
        'feature_records': [english_feature(hm), english_feature(fm)], 'real_pump_validated': False,
        'source': 'archive_lookup', 'simulation_executed': False, 'threshold_policy': policy,
        'qualification_status': 'QUALIFIED',
        'provenance': {
            'model_version': f['model_version'], 'source_code_sha256': f['source_code_sha256'],
            'batches': [r.get('batch') for r in rows], 'raw_sources': [r.get('raw_source') for r in rows],
            'measurement_sources': [hm.get('value_source'), fm.get('value_source')],
            'paired_source': f.get('paired_source'), 'warnings': [r.get('warnings', []) for r in (healthy, fault)],
            'archived_sensor_verdict': fg.get('verdict'), 'archived_threshold_profile': fm.get('threshold_profile'),
            'scope': 'Single directional feature at the requested condition; not an aggregated relation verdict',
            'validation_limit': 'Archive does not supply intended-use validation; cannot cast a physically validated vote',
        },
    }
    return resolved, result, errors
