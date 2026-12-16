"""Validate a native execution export without relabeling replay as local execution."""
import hashlib
import json
from pathlib import Path


def read_export(directory):
    root=Path(directory).resolve()
    receipt=json.loads((root/'native_receipt.json').read_text())
    if (receipt.get('schema_version')!='1.0' or receipt.get('producer')!='workflow.run_matlab_online'
            or receipt.get('execution_mode')!='new_native_pair' or receipt.get('status')!='COMPLETED'
            or not receipt.get('matlab_version') or not receipt.get('started_utc') or not receipt.get('finished_utc')):
        raise ValueError('A completed native execution receipt is required')
    reports=[]
    for label in ('healthy','fault'):
        entry=receipt['reports'][label]
        if entry.get('file')!=label+'.json':raise ValueError('Unexpected native report filename')
        path=(root/entry['file']).resolve()
        if path.parent!=root:raise ValueError('Native export must not reference external files')
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=entry.get('sha256'):raise ValueError('Native report hash mismatch')
        report=json.loads(raw)
        if (report.get('execution_status')!='FINISHED' or report.get('run_status')!='SUCCESS'
                or not entry.get('run_id') or report.get('request',{}).get('run_id')!=entry['run_id']):
            raise ValueError('Native report identity or successful status is missing')
        reports.append(report)
    if receipt['reports']['healthy']['run_id']==receipt['reports']['fault']['run_id']:
        raise ValueError('Native pair must have distinct run IDs')
    from .provenance import matched_sources
    matched_sources(*reports, required=True)
    return reports,receipt
