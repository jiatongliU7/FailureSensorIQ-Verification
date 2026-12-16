"""Server-owned requirements rules. Models may supply evidence, never requirements."""
from copy import deepcopy
import json
import math
from pathlib import Path
import re

from .core import digest


def normalize_relation(value):
    if not isinstance(value, dict):
        raise ValueError('relation must be an object with asset, fault and sensor')
    result = {}
    for name in ('asset', 'fault', 'sensor', 'conditions', 'question_id'):
        item = value.get(name, '')
        if not isinstance(item, str) or len(item) > 4000:
            raise ValueError(name + ' must be text of at most 4000 characters')
        result[name] = item.strip()
    for name in ('asset', 'fault', 'sensor'):
        if not result[name]:
            raise ValueError(name + ' is required')
        result[name] = ' '.join(result[name].casefold().split())
    return result


class RequirementRegistry:
    def __init__(self, path=None, *, rules=None):
        if path is not None and rules is not None:
            raise ValueError('Supply a rules path or rules object, not both')
        path = path or Path(__file__).with_name('rules') / 'pump.json'
        self.rules = deepcopy(rules) if rules is not None else json.loads(Path(path).read_text(encoding='utf-8'))
        self._validate()

    def _validate(self):
        r = self.rules
        if not isinstance(r, dict) or type(r.get('schema_version')) is not int or r['schema_version'] != 1:
            raise ValueError('Requirements rules must have schema_version 1')
        for name in ('id', 'model_version', 'asset', 'source'):
            if not isinstance(r.get(name), str) or not r[name].strip():
                raise ValueError('Rules require nonempty ' + name)
        if r.get('status') not in ('draft', 'confirmed') or r.get('execution') not in ('targeted', 'full'):
            raise ValueError('Invalid rules status or execution mode')
        fields = r.get('fields')
        if not isinstance(fields, dict) or not fields:
            raise ValueError('Rules require field definitions')
        for key, spec in fields.items():
            if not isinstance(key, str) or not re.fullmatch(r'[a-z][a-z0-9_]*', key) or not isinstance(spec, dict):
                raise ValueError('Invalid field definition')
            if spec.get('type') not in ('number', 'string', 'table'):
                raise ValueError('Invalid field type: ' + key)
            if 'default' in spec:
                raise ValueError('Physical defaults are not supported: ' + key)
            for name in ('label', 'unit', 'search_terms'):
                if not isinstance(spec.get(name), str) or not spec[name].strip():
                    raise ValueError(key + ' requires ' + name)
            for name in ('minimum', 'maximum', 'exclusive_minimum'):
                if name in spec and (type(spec[name]) not in (int, float) or not math.isfinite(spec[name])):
                    raise ValueError('Invalid numeric bound for ' + key)
            if 'minimum' in spec and 'maximum' in spec and spec['minimum'] > spec['maximum']:
                raise ValueError('Inverted bounds for ' + key)

        def field_list(items):
            if not isinstance(items, list) or any(not isinstance(x, str) or x not in fields for x in items):
                raise ValueError('Rules reference an unknown field')
        field_list(r.get('common'))
        if not isinstance(r.get('modules'), dict):
            raise ValueError('Rules require modules')
        for name, items in r['modules'].items():
            if not isinstance(name, str) or not name.strip(): raise ValueError('Invalid module name')
            field_list(items)
        for kind in ('faults', 'sensors'):
            if not isinstance(r.get(kind), dict) or not r[kind]:
                raise ValueError('Rules require ' + kind)
            for key, rule in r[kind].items():
                if not isinstance(key, str) or key != ' '.join(key.casefold().split()) or not isinstance(rule, dict):
                    raise ValueError('Invalid ' + kind + ' rule')
                field_list(rule.get('fields'))
                if not isinstance(rule.get('modules'), list) or any(not isinstance(m, str) or m not in r['modules'] for m in rule['modules']):
                    raise ValueError('Rule references an unknown module')

    def plan(self, value, *, simulation_config=None):
        """Expose main's request contract separately from the literature checklist."""
        from .simulator import adapt_simulation, describe_requirements
        evidence_plan = self._evidence_plan(value)
        description = describe_requirements(evidence_plan['relation'])
        handoff = adapt_simulation(evidence_plan['relation'], {}, simulation_config,
                                   run_id='lit_pending')
        return {
            'schema_version': 'simulation-requirements-v2',
            'relation': evidence_plan['relation'], **description,
            'supported': evidence_plan['supported'] and description['supported'],
            'blockers': evidence_plan['blockers'] + ([] if description['supported'] else ['unsupported_simulator_relation']),
            'request_template': handoff['request_template'],
            'missing': handoff['missing'], 'selection_provenance': handoff['selection_provenance'],
            'ready_to_simulate': False,
            'evidence_plan': evidence_plan,
            'retrieval_targets': evidence_plan['retrieval_targets'],
        }

    def _evidence_plan(self, value):
        relation = normalize_relation(value)
        r = self.rules
        blockers = []
        if relation['asset'] != r['asset']:
            blockers.append('unsupported_asset:' + relation['asset'])
        fault, sensor = r['faults'].get(relation['fault']), r['sensors'].get(relation['sensor'])
        if fault is None: blockers.append('unconfigured_fault:' + relation['fault'])
        if sensor is None: blockers.append('unconfigured_sensor:' + relation['sensor'])
        reasons = {}

        def add(keys, reason):
            for key in keys:
                reasons.setdefault(key, []).append(reason)
        add(r['common'], 'common')
        modules = list(r['modules']) if r['execution'] == 'full' else []
        if r['execution'] == 'full':
            for name, rule in r['sensors'].items():
                add(rule['fields'], 'full_observation:' + name)
        for kind, rule in (('fault', fault), ('sensor', sensor)):
            if rule:
                add(rule['fields'], kind + ':' + relation[kind])
                modules.extend(rule['modules'])
        modules = list(dict.fromkeys(modules))
        for module in modules:
            add(r['modules'][module], 'module:' + module)
        required = [{**deepcopy(r['fields'][key]), 'id': key, 'required_by': why}
                    for key, why in reasons.items()]
        if not required: blockers.append('empty_requirements')
        return {
            'schema_version': 1, 'relation': relation,
            'contract': {k: r[k] for k in ('id', 'model_version', 'status', 'source', 'execution')},
            'rules_sha256': digest(r), 'supported': not blockers, 'blockers': blockers,
            'modules': modules, 'required_inputs': required,
            'parameters': {item['id']: None for item in required},
            'missing': [item['id'] for item in required], 'ready_to_simulate': False,
            'retrieval_targets': [self.target(relation, item) for item in required],
        }

    @staticmethod
    def target(relation, field):
        # Common physical data is not needlessly conditioned on a fault or sensor label.
        base = relation['asset']
        if any(x.startswith('fault:') for x in field['required_by']):
            base += ' ' + relation['fault']
        if any(x.startswith('sensor:') for x in field['required_by']):
            base += ' ' + relation['sensor']
        query = ' '.join((base, field['search_terms'], relation['conditions'])).strip()
        return {'field_id': field['id'], 'label': field['label'], 'unit': field['unit'],
                'query': query, 'goal': f"Find stated {field['label']} ({field['unit']}) with device, operating conditions and exact source locations."}


# Unit conversion is explicit; no model-produced expressions are evaluated.
_UNITS = {
    'Pa': ('pressure', 1, 0), 'kPa': ('pressure', 1000, 0), 'bar': ('pressure', 100000, 0),
    'm': ('length', 1, 0), 'mm': ('length', .001, 0), 'um': ('length', .000001, 0),
    'rpm': ('speed', 1, 0), 'rad/s': ('speed', 60 / (2 * math.pi), 0),
    'degC': ('temperature', 1, 0), 'K': ('temperature', 1, -273.15),
    'W': ('power', 1, 0), 'kW': ('power', 1000, 0),
    'm3/s': ('flow', 1, 0), 'm3/h': ('flow', 1 / 3600, 0),
    'Pa*s': ('viscosity', 1, 0), 'cP': ('viscosity', .001, 0),
    'm3': ('volume', 1, 0), 'L': ('volume', .001, 0),
}
_ALIASES = {'°C': 'degC', 'C': 'degC', 'μm': 'um', 'µm': 'um', 'm³/s': 'm3/s', 'm³/h': 'm3/h'}


def _convert(value, source, target):
    source, target = source.strip(), target.strip()
    source, target = _ALIASES.get(source, source), _ALIASES.get(target, target)
    if source == target: return value
    a, b = _UNITS.get(source), _UNITS.get(target)
    if not a or not b or a[0] != b[0] or type(value) not in (int, float):
        raise ValueError('unit_mismatch')
    return (value * a[1] + a[2] - b[2]) / b[1]


def _value(spec, raw):
    kind = spec['type']
    if kind == 'number':
        if type(raw) not in (int, float): raise ValueError('invalid_number')
        try:
            if not math.isfinite(raw): raise ValueError('invalid_number')
        except OverflowError:
            raise ValueError('invalid_number') from None
        if 'minimum' in spec and raw < spec['minimum']: raise ValueError('below_minimum')
        if 'exclusive_minimum' in spec and raw <= spec['exclusive_minimum']: raise ValueError('below_exclusive_minimum')
        if 'maximum' in spec and raw > spec['maximum']: raise ValueError('above_maximum')
        return float(raw)
    elif kind == 'string':
        if not isinstance(raw, str) or not raw.strip(): raise ValueError('invalid_string')
    elif (not isinstance(raw, list) or len(raw) < 2 or any(
            not isinstance(row, list) or len(row) != 2 or any(type(x) not in (int, float) or not math.isfinite(x) for x in row)
            for row in raw)):
        raise ValueError('invalid_table')
    return raw


def _numbers(text):
    text = re.sub(r'(?<=\d),(?=\d{3}(?:\D|$))', '', text)
    return [float(x) for x in re.findall(r'(?<![\w.])[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?', text)]


def _quoted_quantity(text, raw, unit):
    """Require an actual number/unit pair, not just the number somewhere in text."""
    canonical = _ALIASES.get(unit.strip(), unit.strip())
    spellings = {canonical, unit.strip()} | {k for k, v in _ALIASES.items() if v == canonical}
    units = '(?:' + '|'.join(re.escape(x) for x in sorted(spellings, key=len, reverse=True)) + r')(?![\w/*^])'
    number = r'(?<![\w.])([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)'
    text = re.sub(r'(?<=\d),(?=\d{3}(?:\D|$))', '', text)
    patterns = [number + r'\s*' + units, units + r'\s*[=:]\s*' + number]
    return any(math.isclose(raw, float(m.group(1)), rel_tol=1e-12, abs_tol=0)
               for pattern in patterns for m in re.finditer(pattern, text))


def check_parameters(plan, candidates, documents):
    """Recheck raw candidates against exact supplied text. Never trust validation flags."""
    if not isinstance(candidates, list): raise ValueError('parameters must be a list')
    specs = {x['id']: x for x in plan['required_inputs']}
    lookup = {x['id']: x for x in documents}
    valid, invalid = {}, []
    keys = {'field_id', 'value', 'unit', 'doc_id', 'sentence_ids', 'scenario', 'conditions', 'applicability'}
    for item in candidates:
        field = item.get('field_id') if isinstance(item, dict) else None
        try:
            if not isinstance(item, dict) or set(item) != keys: raise ValueError('malformed_parameter')
            if not isinstance(field, str) or field not in specs: raise ValueError('unknown_field')
            spec = specs[field]
            if item['applicability'] != 'matching': raise ValueError('applicability_not_established')
            if any(not isinstance(item[k], str) or not item[k].strip() for k in ('unit', 'scenario', 'conditions', 'doc_id')):
                raise ValueError('missing_scope_or_units')
            doc = lookup.get(item['doc_id'])
            if not doc or doc.get('retracted') or not doc.get('sentences'): raise ValueError('unusable_source')
            ids = item['sentence_ids']
            if not isinstance(ids, list) or not ids or any(type(i) is not int or not 0 <= i < len(doc['sentences']) for i in ids) or len(set(ids)) != len(ids):
                raise ValueError('invalid_sentence_ids')
            quotes = [{'sentence_id': i, 'text': doc['sentences'][i],
                       'locator': (doc.get('locators') or [{} for _ in doc['sentences']])[i]} for i in ids]
            text = ' '.join(q['text'] for q in quotes)
            raw = item['value']
            _value({k: v for k, v in spec.items() if k not in ('minimum', 'maximum', 'exclusive_minimum')}, raw)
            numbers = [raw] if type(raw) in (int, float) else [x for row in raw for x in row] if isinstance(raw, list) else []
            if numbers and any(not any(math.isclose(x, y, rel_tol=1e-12, abs_tol=0) for y in _numbers(text)) for x in numbers):
                raise ValueError('value_not_in_quotes')
            if isinstance(raw, str) and ' '.join(raw.casefold().split()) not in ' '.join(text.casefold().split()):
                raise ValueError('value_not_in_quotes')
            if type(raw) in (int, float) and not _quoted_quantity(text, raw, item['unit']):
                raise ValueError('quantity_unit_not_in_quotes')
            value = _value(spec, _convert(raw, item['unit'], spec['unit']))
            card = {**deepcopy(item), 'normalized_value': value, 'normalized_unit': spec['unit'],
                    'quotes': quotes, 'content_sha256': digest(doc['sentences']),
                    'synthetic_demo': doc.get('synthetic_demo', False)}
            card['evidence_id'] = 'param_' + digest(card)[:24]
            valid.setdefault(field, []).append(card)
        except (ValueError, TypeError) as exc:
            invalid.append({'field_id': field if isinstance(field, str) else None, 'reason': str(exc) if isinstance(exc, ValueError) else 'invalid_parameter_type'})

    parameters, conflicts, evidence = {}, [], []
    for key in specs:
        cards = list({x['evidence_id']: x for x in valid.get(key, [])}.values())
        evidence.extend(cards)
        signatures = {digest(x['normalized_value']) for x in cards}
        # No majority vote or silent overwriting of incompatible parameter estimates.
        if len(signatures) > 1:
            conflicts.append(key)
        parameters[key] = cards[0]['normalized_value'] if cards and key not in conflicts else None
    missing = [key for key, value in parameters.items() if value is None]
    scopes = {(x['doc_id'], x['scenario'], x['conditions']) for x in evidence}
    blockers = list(plan['blockers'])
    if plan['contract']['status'] != 'confirmed': blockers.append('evidence_profile_requires_review')
    if len(scopes) > 1: blockers.append('parameter_scopes_require_reconciliation')
    if any(x['synthetic_demo'] for x in evidence): blockers.append('synthetic_evidence')
    if conflicts: blockers.append('conflicting_parameters')
    if invalid: blockers.append('invalid_parameter_evidence')
    complete = not missing
    ready = complete and not blockers
    return {'parameters': parameters, 'missing': missing, 'conflicts': conflicts,
            'invalid': invalid, 'evidence': evidence, 'blockers': blockers,
            'inputs_complete': complete, 'evidence_ready': ready,
            'checks': 'Types, units, bounds, exact references and stated values checked; applicability remains a model judgement, not independent physical validation.'}
