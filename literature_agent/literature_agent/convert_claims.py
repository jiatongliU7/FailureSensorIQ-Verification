"""Convert positive FailureSensorIQ MCQA relations to templated agent inputs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys


TEMPLATE = (
    'For the asset type "{asset}", measurements of "{sensor}" '
    'can provide diagnostic information about "{fault}".'
)


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{field} must be nonempty text')
    return value.strip()


def convert_records(records):
    """Expand selected positive targets; deduplicate (asset, fault, sensor)."""
    if not isinstance(records, list):
        raise ValueError('Input must be a JSON array of MCQA records')
    claims, seen = [], set()
    for index, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            raise ValueError(f'Record {index} must be an object')
        question = record.get('question')
        if question not in ('relevant_sensors_for_failure_mode', 'relevant_failure_modes_for_sensor'):
            raise ValueError(f'Record {index}: unsupported question {question!r}; only positive relevant_* tasks are supported')
        asset = _text(record.get('asset_class'), 'asset_class')
        forward = question == 'relevant_sensors_for_failure_mode'
        fixed = _text(record.get('failure_mode' if forward else 'sensor'), 'failure_mode' if forward else 'sensor')
        targets = record.get('mc_targets')
        if not isinstance(targets, dict):
            raise ValueError(f'Record {index}: mc_targets must be an object')
        for target, label in targets.items():
            if type(label) is not int or label not in (0, 1):
                raise ValueError(f'Record {index}: mc_targets labels must be integers 0 or 1')
            if label == 0:
                continue
            target = _text(target, 'target')
            fault, sensor = (fixed, target) if forward else (target, fixed)
            key = (asset, fault, sensor)
            if key in seen:
                continue
            seen.add(key)
            identity = sha256(json.dumps(key, ensure_ascii=False).encode('utf-8')).hexdigest()[:16]
            claims.append({
                'claim': TEMPLATE.format(asset=asset, sensor=sensor, fault=fault),
                'asset': asset,
                'fault': fault,
                'sensor': sensor,
                'conditions': '',
                'question_id': 'fsiq-rel-' + identity,
            })
    return claims


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path, help='Positive multi_answer.json or single_answer.json')
    parser.add_argument('--output', required=True, type=Path, help='Agent input JSONL file')
    parser.add_argument('--limit', type=int, help='Write only the first N unique claims')
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error('--limit must be positive')
    try:
        if args.input.resolve() == args.output.resolve():
            raise ValueError('Input and output must be different files')
        records = json.loads(args.input.read_text(encoding='utf-8'))
        claims = convert_records(records)
        if not claims:
            raise ValueError('Input contains no selected positive relations')
        selected = claims[:args.limit]
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(''.join(json.dumps(c, ensure_ascii=False) + '\n' for c in selected), encoding='utf-8')
        print(json.dumps({'source_records': len(records), 'unique_claims': len(claims),
                          'written': len(selected), 'output': str(args.output.resolve())}, ensure_ascii=False))
        return 0
    except (OSError, ValueError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
