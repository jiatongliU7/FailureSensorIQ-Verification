"""Read-only adapters for the v1.10 wide table and future L1/L2 summaries."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

FAULTS = ['healthy', 'bearing_damage', 'bearing_wear', 'damaged_impeller',
          'damaged_seals', 'eccentric_impeller', 'misalignment', 'mounting_fault', 'unbalance']
SENSORS = ['coast_down_time', 'fluid_leakage', 'length_measurement', 'oil_debris',
           'oil_leakage', 'power', 'pressure', 'speed', 'temperature', 'vibration']
OPS = [f'OP{i:02d}' for i in range(1, 10)]


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and np.isfinite(x)


def number(x):
    try:
        v = float(x)
        return v if np.isfinite(v) else None
    except (ValueError, TypeError):
        return None


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def csv_rows(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def csv_source(path, summary_path):
    """Future cloud wide CSV plus its exact paired-threshold summary (no inference of thresholds)."""
    summary = json.loads(Path(summary_path).read_text())
    byid = {r['case_id']: r for r in summary['rows']}
    out = []
    for row in csv_rows(path):
        r = {k: row[k] for k in ['case_id', 'healthy_id', 'model_version', 'batch',
                               'experiment', 'fault_type', 'op', 'status']}
        r.update(severity=int(row['severity']), ambient_C=float(row['ambient_C']),
                 raw_features_available=row['raw_features_available'].lower() == 'true')
        raw = byid[r['case_id']]
        pairs = summary.get('pairs', {}).get(raw['batch'], {}).get(str(raw['index']), {})
        for sensor in SENSORS:
            p = sensor + '__'
            block = {k: row[p+k] for k in ['claim_id', 'coverage', 'path_status', 'verdict', 'numerical_state', 'reason']}
            m = {k: row[p+k] for k in ['feature_key', 'unit', 'value_missing_reason']}
            m.update({k: number(row[p+k]) for k in ['value', 'healthy_value', 'signed_delta',
                     'absolute_delta', 'delta_numerical_error']})
            pair = pairs.get(block['claim_id'] + ':feature', {})
            m.update(component='feature', formal_feature_ready=finite(m['signed_delta']),
                     threshold_main=pair.get('threshold_main'),
                     threshold_numerical_bounds=pair.get('threshold_numerical_bounds'),
                     component_eligible=pair.get('eligible', False),
                     component_numerical_state=pair.get('numerical_state'),
                     numerical_r_bounds=pair.get('numerical_r_bounds'))
            # CSV remains the target source; summary supplies only instrument/numerical metadata.
            if finite(m['signed_delta']) and pair:
                assert np.isclose(abs(m['signed_delta']), pair['delta'], rtol=1e-12, atol=1e-14)
                assert np.isclose(m['delta_numerical_error'], pair['epsilon_delta'], rtol=1e-12, atol=1e-14)
            block['measurements'] = [m]
            r[sensor] = block
        out.append(r)
    return out


def load(config, base):
    if not __debug__:
        raise RuntimeError("Enable Python assertions for archive and split checks. Remove -O or PYTHONOPTIMIZE.")
    paths, timings, raw = {}, {}, []
    def source(name):
        p = (base / name).resolve()
        paths[str(p)] = sha(p)
        return p
    for spec in config['sources']:
        p = source(spec['features'])
        if p.suffix == '.parquet':
            excluded=set(spec.get('exclude_batches', []))
            archive=[r for r in pq.read_table(p).to_pylist() if r['batch'] not in excluded]
            raw.extend(archive)
            if 'cases' not in spec:
                # The release bundles measured total time only. Keep missing stage times null.
                for row in archive:
                    key=row['case_id']
                    if key in timings:
                        raise ValueError('Duplicate case timing: ' + key)
                    timings[key]={'wall_s': row['wall_s']}
                continue
        else:
            companion = spec.get('paired_summary', str(p.with_name('summary.json')))
            raw.extend(csv_source(p, source(companion)))
        for r in csv_rows(source(spec['cases'])):
            if r['case_id'] in timings:
                raise ValueError('Duplicate case timing: ' + r['case_id'])
            timings[r['case_id']] = r
    registry = json.loads(source(config['severities']).read_text())
    opreg = json.loads(source(config['operating_points']).read_text())
    if config.get('modal_review'):
        source(config['modal_review'])
    sev = {(r['fault'].replace(' ', '_'), int(r['level'])): r['value'] for r in registry}
    opmap = {r['id'][-4:]: [r['synchronous_setting_rad_s'], r['K_total']] for r in opreg}
    rows = [r for r in raw if r['experiment'] == 'steady' and r['status'] == 'COMPLETE']
    assert len({r['case_id'] for r in rows}) == len(rows), 'Duplicate feature case IDs'
    for r in rows:
        assert r['model_version'] == config['model_version'], 'Do not mix V9-B or another parameter version'
        assert r['raw_features_available'] is True and r['case_id'] in timings
        assert r['op'] in OPS and r['fault_type'] in FAULTS
    byid = {r['case_id']: r for r in rows}
    for r in rows:
        h = byid[r['healthy_id']]
        assert h['fault_type'] == 'healthy' and h['op'] == r['op'] and h['ambient_C'] == r['ambient_C']
        if r['fault_type'] != 'healthy':
            for sensor in SENSORS:
                hv = {m['feature_key']: m['value'] for m in h[sensor]['measurements']}
                for m in r[sensor]['measurements']:
                    if finite(m.get('signed_delta')):
                        assert m['feature_key'] in hv and finite(hv[m['feature_key']])
                        assert np.isclose(m['healthy_value'], hv[m['feature_key']], rtol=1e-12, atol=1e-14)
                        assert np.isclose(m['signed_delta'], m['value']-m['healthy_value'], rtol=1e-12, atol=1e-14)
    keys, primary = set(), set()
    for r in rows:
        if r['fault_type'] == 'healthy':
            continue
        for s in SENSORS:
            b = r[s]
            if b['coverage'] not in ('直接输出', '可推导') or b['path_status'] != '接通':
                continue
            for m in b['measurements']:
                if m['component'] not in ('feature', 'harmonic2', 'harmonic3') or not finite(m.get('signed_delta')):
                    continue
                key = (s, m['feature_key'], m['unit'])
                keys.add(key)
                if m['component'] == 'feature':
                    primary.add(key)
    keys = sorted(keys)
    index = {k: i for i, k in enumerate(keys)}
    y = np.full((len(rows), len(keys)), np.nan)
    x = np.zeros((len(rows), len(FAULTS)+4), dtype=np.float64)
    for i, r in enumerate(rows):
        f = r['fault_type']
        x[i, FAULTS.index(f)] = 1
        s = 0. if f == 'healthy' else sev[(f, int(r['severity']))]/sev[(f, 3)]
        x[i, len(FAULTS):] = [s, *opmap[r['op']], float(r['ambient_C'])]
        for sensor in SENSORS:
            b = r[sensor]
            if b['coverage'] not in ('直接输出', '可推导') or b['path_status'] != '接通':
                continue
            for m in b['measurements']:
                key = (sensor, m['feature_key'], m['unit'])
                if key not in index:
                    continue
                if f == 'healthy' and finite(m.get('value')) and m.get('formal_feature_ready'):
                    y[i, index[key]] = 0.  # exact identity h-h, never an unavailable reading
                elif f != 'healthy' and m['component'] in ('feature','harmonic2','harmonic3') and finite(m.get('signed_delta')):
                    y[i, index[key]] = m['signed_delta']
    return dict(rows=rows, x=x, y=y, keys=keys, primary=primary, index=index,
                timings=timings, sources=paths, raw_count=len(raw), severity_values=sev)


def splits(data, config):
    """No random case split; OP grouping includes every temperature/fault and its baseline."""
    rows = data['rows']
    folds = []
    assert set(config['split_A_validation']) == set(OPS)
    for op in OPS:
        val = config['split_A_validation'][op]
        assert val in OPS and val != op
        folds.append(dict(name='A_'+op, split='A', train=[i for i,r in enumerate(rows) if r['op'] not in (op,val)],
                          val=[i for i,r in enumerate(rows) if r['op'] == val],
                          test=[i for i,r in enumerate(rows) if r['op'] == op]))
    needed = {(f,l,op) for f in FAULTS[2:] for l in (1,2) for op in OPS}
    present = {(r['fault_type'],int(r['severity']),r['op']) for r in rows if r['ambient_C']==25}
    missing = sorted(needed-present)
    if not missing:
        pool = [i for i,r in enumerate(rows) if r['ambient_C']==25 and r['fault_type']!='bearing_damage']
        folds.append(dict(name='B_L2', split='B',
            train=[i for i in pool if rows[i]['severity'] in (0,1,3) and rows[i]['op']!='OP05'],
            val=[i for i in pool if rows[i]['severity'] in (0,1,3) and rows[i]['op']=='OP05'],
            test=[i for i in pool if rows[i]['severity']==2]))
    return folds, dict(enabled=not missing, missing_L1_L2_cases=len(missing),
                       reason='Requires all 126 completed L1/L2 cases at 25 C; no synthetic labels')


def scales(data, ids):
    ids = [i for i in ids if data['rows'][i]['fault_type'] != 'healthy']
    values = data['y'][ids]
    count = np.isfinite(values).sum(axis=0)
    scale = np.sqrt(np.nansum(values**2, axis=0)/np.maximum(1, count))
    return np.where((count>0) & (scale>0), scale, np.nan)
