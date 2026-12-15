"""Deterministic adapter for main's MATLAB case interface; never executes a solver.

Literature parameters remain evidence. Only native, explicitly selected execution
coordinates enter a request; no physical override, nearest level or guessed OP.
"""
from copy import deepcopy
from functools import cache
import json
import math
from pathlib import Path
import re
from uuid import uuid4


RULES = Path(__file__).with_name('rules')


@cache
def _contract():
    return json.loads((RULES / 'simulator_contract.json').read_text(encoding='utf-8'))


def contract():
    return deepcopy(_contract())


@cache
def _schema():
    return json.loads((RULES / 'simulator_input.schema.json').read_text(encoding='utf-8'))


def input_schema():
    return deepcopy(_schema())


@cache
def _case_schema():
    return next(s for s in _schema()['oneOf'] if s['properties']['schema_version']['const'] == '3.0')


def _matches(value, schema):
    """Validate the JSON Schema subset used by the bundled main input contract."""
    if 'const' in schema and (value != schema['const'] or isinstance(value, bool) != isinstance(schema['const'], bool)):
        return False
    if 'enum' in schema and not any(value == x and isinstance(value, bool) == isinstance(x, bool) for x in schema['enum']):
        return False
    kind = schema.get('type')
    if kind == 'object':
        if not isinstance(value, dict) or not all(isinstance(k, str) for k in value): return False
        props = schema.get('properties', {})
        if any(k not in value for k in schema.get('required', [])): return False
        if schema.get('additionalProperties') is False and set(value) - set(props): return False
        if any(not _matches(v, props[k]) for k, v in value.items() if k in props): return False
        if 'maxProperties' in schema and len(value) > schema['maxProperties']: return False
    elif kind == 'string':
        if not isinstance(value, str): return False
        if 'pattern' in schema and re.fullmatch(schema['pattern'], value) is None: return False
    elif kind in ('integer', 'number'):
        if type(value) not in (int, float): return False
        try:
            if not math.isfinite(value): return False
        except OverflowError:
            return False
        if kind == 'integer' and int(value) != value: return False
        if 'minimum' in schema and value < schema['minimum']: return False
        if 'maximum' in schema and value > schema['maximum']: return False
    if 'not' in schema and _matches(value, schema['not']): return False
    if 'oneOf' in schema and sum(_matches(value, s) for s in schema['oneOf']) != 1: return False
    if any(not _matches(value, s) for s in schema.get('allOf', [])): return False
    if isinstance(value, dict):
        if any(not _matches(value[k], s) for k, s in schema.get('properties', {}).items() if k in value): return False
        if any(k not in value for k in schema.get('required', [])): return False
    if 'if' in schema:
        branch = schema.get('then', {}) if _matches(value, schema['if']) else schema.get('else', {})
        if not _matches(value, branch): return False
    return True


def validate_simulator_input(value):
    """Return a copy only if the exact main case contract accepts the request."""
    if not _matches(value, _case_schema()):
        raise ValueError('Request does not match main simulator case schema 3.0')
    # MATLAB's request validator also rejects newline/path-control run IDs.
    if re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,63}', value['run_id']) is None:
        raise ValueError('Unsafe simulator run_id')
    return deepcopy(value)


def _relation(value):
    if not isinstance(value, dict): raise ValueError('Relation must be an object')
    result = {}
    for name in ('asset', 'fault', 'sensor'):
        if not isinstance(value.get(name), str): raise ValueError('Relation requires ' + name)
        result[name] = ' '.join(value[name].casefold().split())
    return result


def _properties(fault_type):
    props = deepcopy(_case_schema()['properties'])
    variants = {'damaged_seals': ['primary', 'face_opening', 'wear_ring'],
                'misalignment': ['primary', 'parallel_only', 'angular_only']}
    props['variant']['enum'] = variants.get(fault_type, ['primary'])
    if fault_type == 'healthy': props['severity']['const'] = 0
    return props


def describe_requirements(relation):
    r, c = _relation(relation), _contract()
    fault = c['faults'].get(r['fault'])
    observation = c['observations'].get(r['fault'] + '|' + r['sensor'])
    recognized = r['asset'] == 'pump' and fault is not None and observation is not None
    props = _properties(fault)
    fields = [{'id': name, **props[name], 'required': name in _case_schema()['required'],
               'source': 'protocol' if name in ('schema_version', 'operation', 'run_id') else
                         'relation' if name == 'fault_type' else 'explicit_execution_selection'}
              for name in props]
    return {
        'contract': {k: deepcopy(c[k]) for k in ('id', 'schema_version', 'operation', 'interface_version', 'model_revision', 'source_commit', 'source_files')},
        'required_inputs': fields,
        'supported': recognized,
        'observation': deepcopy(observation),
        'selection_options': {
            'operating_points': deepcopy(c['operating_points']),
            'severity_definitions': [deepcopy(x) for x in c['severity_definitions'] if x['fault'] == r['fault']],
            'variants': props['variant']['enum'],
            'ambient_C': props['ambient_C']['enum'], 'scenario_id': list(c['scenarios']),
        },
        'notes': [
            'case always uses the registered coupled model; sensor selects a returned observation, not active modules.',
            'Physical values in literature evidence are not accepted as parameter overrides.',
            'scenario_id is optional in main (which defaults to NOM); this adapter requires an explicit choice to avoid silently selecting a physical scenario.',
            'Contract compatibility does not establish evidence completeness, modeled observation availability or physical validity.',
        ],
    }


def check_selection(relation, selection):
    """Validate supplied coordinates before any billable literature operation."""
    if selection is None: return {}
    if not isinstance(selection, dict): raise ValueError('simulation_config must be an object')
    r, c = _relation(relation), _contract()
    fault = c['faults'].get(r['fault'])
    props = _properties(fault)
    if set(selection) - set(props): raise ValueError('Unknown simulator selection fields; physical overrides are not accepted')
    for name, value in selection.items():
        if not _matches(value, props[name]): raise ValueError('Invalid simulator selection: ' + name)
    if 'fault_type' in selection and selection['fault_type'] != fault:
        raise ValueError('Selected fault_type conflicts with the input relation')
    return deepcopy(selection)


def adapt_simulation(relation, evidence, selection=None, *, run_id=None):
    """Keep evidence and native requests separate, with explicit missing choices."""
    r, c = _relation(relation), _contract()
    description = describe_requirements(r)
    chosen = check_selection(r, selection)
    request = {'schema_version': '3.0', 'operation': 'case',
               'run_id': run_id or 'lit_' + uuid4().hex}
    if description['supported']:
        request['fault_type'] = c['faults'][r['fault']]
        # This is forced by the contract, not a selected fault variant.
        if len(description['selection_options']['variants']) == 1: request['variant'] = 'primary'
    request.update(chosen)
    required = list(_case_schema()['required']) + ['scenario_id']
    missing = [name for name in required if name not in request]
    valid = description['supported'] and not missing
    if valid: request = validate_simulator_input(request)
    blockers = list(evidence.get('blockers', []))
    if not description['supported']: blockers.append('unsupported_simulator_relation')
    if missing: blockers.append('missing_simulator_selection')
    ready = valid and evidence.get('evidence_ready', False) and not blockers
    return {
        'contract': description['contract'], 'parameters': deepcopy(evidence.get('parameters', {})),
        'evidence_complete': evidence.get('inputs_complete', False),
        'evidence_ready': evidence.get('evidence_ready', False),
        'missing_evidence': list(evidence.get('missing', [])),
        'invalid': deepcopy(evidence.get('invalid', [])), 'conflicts': list(evidence.get('conflicts', [])),
        'evidence': deepcopy(evidence.get('evidence', [])),
        'blockers': list(dict.fromkeys(blockers)), 'missing': missing,
        'inputs_complete': valid, 'request_valid': valid, 'ready_to_simulate': ready,
        'simulator_input': request if valid else None,
        'request_template': request, 'observation': description['observation'],
        'selection_provenance': {k: 'explicit_execution_selection' if k in chosen else
                                 'relation' if k == 'fault_type' else 'protocol'
                                 for k in request},
        'checks': 'Native case schema checked; physical parameters retained as evidence only. request_valid is interface compatibility, not evidence approval or solver success.',
    }


def export_simulator_input(report, simulation_config=None):
    """Offline projection of a preparation report/requirements plan into native JSON.

    Evidence booleans from an edited report are never used to approve science.
    Existing explicit selections may be reused; evidence values never set OPs.
    """
    if not isinstance(report, dict): raise ValueError('Expected a preparation report or requirements plan')
    relation = report.get('input', report.get('relation'))
    if not isinstance(relation, dict): raise ValueError('Report has no raw relation')
    saved = report.get('simulation_handoff', {})
    if not isinstance(saved, dict): raise ValueError('Invalid simulation_handoff')
    template = saved.get('request_template', report.get('request_template', {}))
    if not isinstance(template, dict): raise ValueError('Invalid request_template')
    # Reuse only explicitly selected native coordinates, never a claimed validity flag.
    provenance = saved.get('selection_provenance', report.get('selection_provenance', {}))
    if not isinstance(provenance, dict): raise ValueError('Invalid selection_provenance')
    selection = {k: v for k, v in template.items() if provenance.get(k) == 'explicit_execution_selection'}
    selection.update(check_selection(relation, simulation_config))
    result = adapt_simulation(relation, {}, selection)
    if not result['request_valid']:
        raise ValueError('Cannot export simulator request: ' + ', '.join(result['blockers'] + result['missing']))
    return result['simulator_input']
