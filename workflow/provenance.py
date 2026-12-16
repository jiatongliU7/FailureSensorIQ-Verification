"""Compare native implementation identities without guessing absent provenance."""
import re

REQUIRED = {'src/v8_run.m', 'src/vs_case.m', 'src/python/case_features.py'}


def source_map(report):
    provenance = report.get('provenance')
    if provenance is None:
        return None
    if not isinstance(provenance, dict) or not isinstance(provenance.get('files'), list):
        raise ValueError('Native source provenance is malformed')
    result = {}
    for item in provenance['files']:
        if not isinstance(item, dict):
            raise ValueError('Native source entry is malformed')
        path, digest = item.get('path'), item.get('sha256')
        if not isinstance(path, str) or not path.startswith('src/'):
            continue
        if path in result or not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest):
            raise ValueError('Native source digest is invalid or duplicated')
        result[path] = digest
    if not REQUIRED <= result.keys():
        raise ValueError('Native source provenance omits required implementation files')
    return result


def matched_sources(healthy, fault, required=False):
    h, f = source_map(healthy), source_map(fault)
    if h is None and f is None and not required:
        return False  # Compact historical previews are version-only, never fresh-run proof.
    if h is None or f is None or h != f:
        raise ValueError('Healthy/fault native source revisions do not match')
    for report in (healthy, fault):
        scenario = report.get('scenario')
        if (not isinstance(scenario, dict) or not isinstance(scenario.get('values'), dict) or not scenario['values']
                or scenario.get('id') != report.get('request', {}).get('scenario_id')):
            raise ValueError('Resolved native parameter scenario is missing or inconsistent')
    if healthy.get('scenario') != fault.get('scenario'):
        raise ValueError('Resolved parameter scenarios do not match')
    return True
