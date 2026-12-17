"""Preflight and run an auditable verification pipeline; no silent demo fallback."""
import argparse
import asyncio
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.parse import urlsplit
from uuid import uuid4

from .judge import read_json, literature_result, simulation_result, combine, finite

ROOT = Path(__file__).resolve().parents[1]


class Blocked(RuntimeError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def write(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def literature_settings(config):
    # Source checkout execution; no global installation or path modification needed.
    sys.path.insert(0, str(ROOT / 'literature_agent'))
    from literature_agent.config import Settings
    return Settings.load(config)


def resumed_literature(directory):
    source = Path(directory)
    report_path = source / 'literature.json'
    receipt = read_json(source / 'literature-receipt.json')
    if (receipt.get('origin') != 'live' or receipt.get('model_backend') not in ('ollama', 'openai_compatible')
            or receipt.get('report_sha256') != hashlib.sha256(report_path.read_bytes()).hexdigest()
            or not receipt.get('model')):
        raise ValueError('Live literature receipt is missing or mismatched')
    report = read_json(report_path)
    if receipt.get('run_id') != report.get('run_id') or not report.get('model_calls'):
        raise ValueError('Live literature receipt has no matching model calls')
    return report, receipt


def preflight(args, claim):
    issues = []
    def missing(code, message):
        issues.append({'code': code, 'message': message})
    spec = claim.get('simulation', {})
    if spec.get('direction') not in ('increase', 'decrease'):
        missing('CLAIM', 'Specify simulation.direction as increase or decrease')
    if (type(spec.get('op')) is not int or not 1 <= spec['op'] <= 9
            or not all(k in spec for k in ('fault_type', 'severity', 'ambient_C', 'scenario_id', 'variant', 'feature', 'unit', 'measurement_point'))
            or not isinstance(spec.get('feature'), str) or len(spec['feature'].split('.')) != 2):
        missing('CLAIM', 'A complete single-feature simulation specification with op 1..9 is required')
    if spec.get('threshold_policy', 'configured') not in ('configured', 'archive', 'registered_ACC_ORD'):
        missing('THRESHOLD', 'Unknown threshold policy')
    elif spec.get('threshold_policy') == 'registered_ACC_ORD':
        if args.simulation == 'mcp':
            missing('THRESHOLD', 'Registered ACC_ORD requires native reports; use archive policy for MCP')
        if any(spec.get(k) is not None for k in ('threshold', 'threshold_source', 'threshold_numerical_bounds')):
            missing('THRESHOLD', 'Registered formula cannot override configured threshold fields')
        if spec.get('feature') not in {f'vibration.housing_{a}_{k}x_peak' for a in 'xy' for k in (1,2)}:
            missing('THRESHOLD', 'Registered ACC_ORD supports native housing X/Y 1x/2x only')
    elif spec.get('threshold_policy') == 'archive':
        if args.simulation == 'matlab':
            missing('THRESHOLD', 'Archive threshold policy cannot be used for a new MATLAB run')
        if any(spec.get(k) is not None for k in ('threshold', 'threshold_source', 'threshold_numerical_bounds')):
            missing('THRESHOLD', 'Archive policy must not also configure threshold fields')
    elif not finite(spec.get('threshold')) or spec['threshold'] <= 0 or not spec.get('threshold_source'):
        missing('THRESHOLD', 'Provide a positive threshold and threshold_source; no threshold is invented')
    if spec.get('threshold_policy', 'configured') == 'configured' and finite(spec.get('threshold')):
        bounds = spec.get('threshold_numerical_bounds', [spec['threshold'], spec['threshold']])
        if (not isinstance(bounds, (list, tuple)) or len(bounds) != 2 or not all(finite(v) for v in bounds)
                or not 0 < bounds[0] <= spec['threshold'] <= bounds[1]):
            missing('THRESHOLD', 'Threshold bounds must be positive, ordered and contain threshold')
    if not isinstance(claim.get('literature_input'), dict) or not claim['literature_input'].get('claim'):
        missing('CLAIM', 'literature_input must contain a precise proposition')
    for option in ('review', 'literature_report', 'healthy_report', 'fault_report'):
        value = getattr(args, option)
        if value and not Path(value).is_file():
            missing('INPUT_FILE', f'{option} does not exist')
    if args.literature == 'saved' and not args.literature_report:
        missing('LITERATURE_REPORT', 'saved literature requires --literature-report')
    if args.resume_literature and args.literature != 'live':
        missing('RESUME_MODE', '--resume-literature requires --literature live')
    if args.literature == 'live' and args.resume_literature:
        try:
            report, _ = resumed_literature(args.resume_literature)
            if report.get('input') != claim.get('literature_input'):
                missing('LITERATURE_INPUT', 'Resumed report differs from the configured input')
        except (OSError, ValueError, KeyError, TypeError):
            missing('RESUME_RECEIPT', 'A matching live literature report and hash receipt are required')
    elif args.literature == 'live':
        if not args.literature_config:
            missing('MODEL_CONFIG', 'live literature requires --literature-config')
        else:
            try:
                cfg = literature_settings(args.literature_config)
                if cfg.model_backend == 'none' or not cfg.model.strip() or any(x in cfg.model.upper() for x in ('REPLACE_', 'YOUR_MODEL', 'CHANGE_ME')):
                    missing('MODEL_CONFIG', 'Configure a real model/backend; a dry run cannot satisfy live mode')
                if cfg.model_backend == 'openai_compatible':
                    endpoint = cfg.model_base_url or 'https://api.openai.com/v1'
                    parsed = urlsplit(endpoint)
                    if parsed.scheme not in ('http', 'https') or not parsed.hostname:
                        missing('MODEL_ENDPOINT', 'Configure a valid model base URL')
                    if parsed.hostname not in ('localhost', '127.0.0.1', '::1') and not os.environ.get(cfg.model_key_env):
                        missing('MODEL_CREDENTIAL', f'Set environment variable {cfg.model_key_env}; do not put secrets in files or reports')
                for corpus in cfg.corpus_paths:
                    if not Path(corpus).is_file():
                        missing('CORPUS', 'A configured corpus file does not exist')
            except (OSError, ValueError, TypeError) as error:
                missing('MODEL_CONFIG', f'Invalid literature configuration ({type(error).__name__})')
    if args.simulation == 'online-export':
        if not args.native_export:
            missing('NATIVE_EXPORT', 'Provide --native-export with a completed MATLAB Online export directory')
        else:
            try:
                from .native_export import read_export
                read_export(args.native_export)
            except (OSError, ValueError, KeyError, TypeError):
                missing('NATIVE_EXPORT', 'Native export is incomplete, unsuccessful or its hashes/identities do not match')
    if args.simulation == 'saved' and not (args.healthy_report and args.fault_report):
        missing('SIMULATION_REPORTS', 'saved simulation requires --healthy-report and --fault-report')
    if args.simulation == 'mcp':
        for package in ('mcp', 'numpy', 'pyarrow', 'jsonschema'):
            if importlib.util.find_spec(package) is None:
                missing('DEPENDENCY', f'Install workflow/requirements.txt: missing {package}')
        if not (ROOT / 'pump_mcp/server.py').is_file():
            missing('PUMP_SERVICE', 'Pump MCP package is absent; include the pump service branch')
        if spec.get('scenario_id') != 'NOM' or spec.get('variant') != 'primary':
            missing('MCP_SCOPE', 'This MCP archive supports NOM/primary only; no scenario or variant substitution')
    if args.shared_fft:
        if args.simulation != 'matlab':
            missing('FFT_MODE', 'Shared FFT requires fresh native waveforms and --simulation matlab')
        if not os.access(ROOT/'workflow/fft_python.sh', os.X_OK) or not (ROOT/'simulation_optimization/shared_features.py').is_file():
            missing('FFT_BACKEND', 'Shared FFT feature extractor is unavailable')
    if args.simulation == 'matlab':
        if spec.get('variant') != 'primary':
            missing('MATLAB_SCOPE', 'Only primary pairs are supported: a healthy request cannot use a fault-only variant')
        if not shutil.which(args.matlab):
            missing('MATLAB', 'Provide a licensed MATLAB executable via --matlab (or PATH)')
        if not (ROOT / 'pump_simulator/src/v8_run.m').is_file():
            missing('MATLAB_PACKAGE', 'Native pump runtime is absent')
        for package in ('numpy', 'scipy'):
            if importlib.util.find_spec(package) is None:
                missing('DEPENDENCY', f'MATLAB case postprocessing needs Python {package}')
    return {'ready': not issues, 'issues': issues,
            'scope': {'literature': args.literature, 'simulation': args.simulation},
            'full_acceptance_candidate': args.literature == 'live' and args.simulation in ('matlab', 'online-export'),
            'note': 'Configuration checks do not prove provider connectivity, license availability or scientific validity'}


async def mcp_pair(spec, timeout):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    async def call():
        params = StdioServerParameters(command=sys.executable, args=['-B', '-m', 'pump_mcp.server'], cwd=str(ROOT))
        async with stdio_client(params) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                reports = []
                for fault, severity in (('healthy', 0), (spec['fault_type'], spec['severity'])):
                    result = await session.call_tool('run_simulation', {
                        'fault_type': fault, 'severity': severity, 'op': f"OP{spec['op']:02d}",
                        'ambient_C': spec['ambient_C'], 'experiment': 'steady',
                        'sensors': [spec['feature'].split('.')[0]], 'mode': 'lookup_only'})
                    if result.isError or not isinstance(result.structuredContent, dict):
                        raise Blocked('MCP_TOOL', 'Pump MCP tool failed or returned no structured response')
                    reports.append(result.structuredContent)
                return reports
    return await asyncio.wait_for(call(), timeout)


def matlab_pair(spec, out, args):
    reports = []
    root = ROOT / 'pump_simulator'
    python = sys.executable
    if args.shared_fft:
        python = str(ROOT / 'workflow/fft_python.sh')
        script = ROOT / 'simulation_optimization/shared_features.py'
        write(out / 'feature-backend.json', {'backend':'shared_fft', 'script':script.name,
              'sha256':hashlib.sha256(script.read_bytes()).hexdigest()})
    quote = lambda value: "'" + str(value).replace("'", "''") + "'"
    for label, fault, severity in (('healthy', 'healthy', 0), ('fault', spec['fault_type'], spec['severity'])):
        request = dict(schema_version='3.0', operation='case', run_id='workflow_' + label + '_' + uuid4().hex,
                       fault_type=fault, severity=severity, variant=spec['variant'], op=spec['op'],
                       ambient_C=spec['ambient_C'], scenario_id=spec['scenario_id'])
        # Fault variants are not compatible with the simulator's healthy request.
        if label == 'healthy':
            request['variant'] = 'primary'
        request_path, response_path = out / (label + '-request.json'), out / (label + '-native.json')
        write(request_path, request)
        command = (f"addpath({quote(root / 'src')}); setenv('V8_PYTHON',{quote(python)}); "
                   f"setenv('WORKFLOW_FEATURE_PYTHON',{quote(sys.executable)}); "
                   f"v8_run({quote(request_path)},{quote(response_path)});")
        with (out / (label + '-matlab.log')).open('x') as log:
            result = subprocess.run([args.matlab, '-batch', command], cwd=root, stdout=log,
                                    stderr=subprocess.STDOUT, timeout=args.timeout, check=False)
        if result.returncode or not response_path.is_file():
            raise Blocked('MATLAB_EXECUTION', f'{label} MATLAB invocation failed; inspect its log')
        report = read_json(response_path)
        reports.append(report)
        if report.get('execution_status') != 'FINISHED' or report.get('run_status') != 'SUCCESS':
            raise Blocked('MATLAB_QUALIFICATION', f'{label} MATLAB case did not finish successfully; native receipt retained')
    return reports


def checked_literature(args, claim, out):
    if args.literature == 'none':
        return None
    receipt = None
    if args.literature == 'live' and args.resume_literature:
        report, receipt = resumed_literature(args.resume_literature)
    elif args.literature == 'live':
        cfg = literature_settings(args.literature_config)
        cfg.data_dir = str(out / 'literature-store')
        from literature_agent.agent import LiteratureAgent
        report = LiteratureAgent(cfg).verify(claim['literature_input'], dry_run=False)
        receipt = {'origin': 'live', 'model_backend': cfg.model_backend, 'model': cfg.model, 'run_id': report.get('run_id')}
    else:
        report = read_json(args.literature_report)
    write(out / 'literature.json', report)
    if receipt is not None:
        receipt = dict(receipt, report_sha256=hashlib.sha256((out / 'literature.json').read_bytes()).hexdigest())
        write(out / 'literature-receipt.json', receipt)
    if report.get('input') != claim['literature_input']:
        raise Blocked('LITERATURE_INPUT', 'Literature report differs from the exact configured input')
    if report.get('status') not in ('completed', 'no_evidence') or report.get('errors') or report.get('demo_only'):
        raise Blocked('LITERATURE_EXECUTION', 'Literature must complete without demo evidence or execution errors; inspect literature.json')
    if args.review_policy == 'model' and args.review:
        raise Blocked('REVIEW_POLICY', 'Choose either a review file or model scope assessment')
    if args.review_policy == 'model':
        # Explicit opt-in: these are model-assessed candidates, not human-reviewed evidence.
        selected = [e['evidence_id'] for e in report.get('evidence', [])
                    if isinstance(e, dict) and isinstance(e.get('evidence_id'), str)
                    and e.get('stance') in ('SUPPORTS', 'CONTRADICTS')
                    and not e.get('synthetic_demo')
                    and any(isinstance(q, dict) and isinstance(q.get('text'), str)
                            and q['text'].strip() for q in (e.get('quotes') or []))]
        claim['applicable_evidence_ids'] = selected
        review = {'claim_id': claim.get('claim_id'), 'report_run_id': report.get('run_id'),
                  'applicable_evidence_ids': selected, 'review_kind': 'MODEL_SCOPE_ASSESSMENT',
                  'human_domain_validation': False,
                  'limitation': 'Uses upstream model scope assessment; semantic applicability has not been independently reviewed.'}
        write(out / 'review.json', review)
    if args.review:
        review = read_json(args.review)
        if review.get('claim_id') != claim.get('claim_id') or review.get('report_run_id') != report.get('run_id'):
            raise Blocked('REVIEW_IDENTITY', 'Review must identify this claim and this literature report run_id')
        claim['applicable_evidence_ids'] = review.get('applicable_evidence_ids')
        write(out / 'review.json', review)
    reviewed = claim.get('applicable_evidence_ids', [])
    evidence = report.get('evidence', [])
    valid_ids = {e.get('evidence_id') for e in evidence if isinstance(e, dict)}
    if not isinstance(reviewed, list) or any(not isinstance(i, str) for i in reviewed) or len(set(reviewed)) != len(reviewed) or not set(reviewed) <= valid_ids:
        raise Blocked('REVIEW_IDS', 'Reviewed IDs must be unique and present in this report')
    if evidence and not reviewed and not args.review and args.review_policy == 'manual':
        write(out / 'review-needed.json', {'claim_id': claim.get('claim_id'), 'report_run_id': report.get('run_id'),
              'applicable_evidence_ids': [], 'instruction': 'Review quoted evidence manually; list applicable IDs, or explicitly approve an empty selection. Resume a live run with --literature live --resume-literature RUN_DIR --review PATH, or replay with --literature saved.'})
        raise Blocked('EVIDENCE_REVIEW_REQUIRED', 'Evidence saved; manual applicability review is required before simulation')
    return report


def execute(args):
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    summary = {'pipeline_status': 'RUNNING', 'full_acceptance_passed': False, 'issues': [],
               'literature_mode': args.literature, 'simulation_mode': args.simulation, 'stages': []}
    try:
        claim = read_json(args.claim)
        write(out / 'claim.json', claim)
        check = preflight(args, claim)
        write(out / 'preflight.json', check)
        if not check['ready']:
            summary['issues'] = check['issues']
            raise Blocked('PREFLIGHT', 'Required configuration is missing; see preflight.json')
        tick = time.monotonic()
        literature = checked_literature(args, claim, out)
        summary['literature_s'] = time.monotonic() - tick
        summary['stages'].append({'stage': 'literature', 'status': 'OMITTED_EXPLICITLY' if literature is None else literature['status'], 'resumed_live_report': bool(args.resume_literature)})
        spec = claim['simulation']
        if args.simulation == 'mcp':
            tick = time.monotonic()
            healthy, fault = asyncio.run(mcp_pair(spec, args.timeout))
            summary['mcp_s'] = time.monotonic() - tick
        elif args.simulation == 'matlab':
            healthy, fault = matlab_pair(spec, out, args)
        elif args.simulation == 'online-export':
            from .native_export import read_export
            (healthy, fault), receipt = read_export(args.native_export)
            write(out / 'native_receipt.json', receipt)
            summary['native_export'] = {'hashes_verified': True, 'producer': receipt['producer'],
                                        'matlab_version': receipt['matlab_version'], 'execution_mode': receipt['execution_mode'],
                                        'started_utc': receipt['started_utc'], 'finished_utc': receipt['finished_utc']}
        else:
            healthy, fault = read_json(args.healthy_report), read_json(args.fault_report)
        write(out / 'healthy.json', healthy)
        write(out / 'fault.json', fault)
        tick = time.monotonic()
        simulation = simulation_result(spec, healthy, fault)
        lit = literature_result(claim, literature)
        if args.review_policy == 'model':
            lit['scope_assessment'] = 'MODEL_ONLY_NOT_HUMAN_REVIEWED'
        judgment = {'claim': claim, 'literature': lit, 'simulation': simulation, 'final': combine(lit, simulation)}
        summary['judge_s'] = time.monotonic() - tick
        write(out / 'judgment.json', judgment)
        write(out / 'effective-claim.json', claim)
        summary['final'] = judgment['final']
        summary['stages'].append({'stage': 'simulation', 'source': simulation.get('source', 'native_report'),
                                  'simulation_executed': args.simulation == 'matlab',
                                  'external_native_receipt_verified': args.simulation == 'online-export',
                                  'qualified_pair_evaluated': 'r_lo' in simulation})
        if 'r_lo' not in simulation:
            raise Blocked(simulation.get('error_code', 'SIMULATION_NOT_READY'), simulation.get('reason', 'Simulation feature not qualified'))
        summary['pipeline_status'] = 'COMPLETED'
        summary['scope'] = ('LIVE_WITH_NATIVE_EXPORT' if args.simulation == 'online-export' else 'LIVE_NEW_SIMULATION') if check['full_acceptance_candidate'] else 'OFFLINE_OR_REPLAY'
        summary['full_acceptance_passed'] = check['full_acceptance_candidate'] and bool(literature.get('model_calls'))
        summary['note'] = 'Completion does not imply a conclusive verdict or real-pump validation; archive/replay runs cannot satisfy live acceptance'
        code = 0
    except Blocked as error:
        summary['pipeline_status'] = 'BLOCKED'
        summary['issues'].append({'code': error.code, 'message': str(error)})
        code = 2
    except Exception as error:
        summary['pipeline_status'] = 'FAILED'
        # Do not serialize provider exceptions, endpoints or environment values.
        summary['issues'].append({'code': type(error).__name__, 'message': 'Execution failed; inspect retained stage artifacts and configuration'})
        code = 1
    summary['wall_s'] = time.monotonic() - started
    write(out / 'summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return code


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=('preflight', 'run'))
    p.add_argument('--claim', required=True)
    p.add_argument('--simulation', choices=('mcp', 'saved', 'matlab', 'online-export'), default='mcp')
    p.add_argument('--literature', choices=('live', 'saved', 'none'), default='live')
    p.add_argument('--literature-config')
    p.add_argument('--literature-report')
    p.add_argument('--resume-literature', help='Reuse a prior live report with matching hash receipt after manual review')
    p.add_argument('--review-policy', choices=('manual', 'model'), default='manual', help='Explicit model-only scope assessment for unattended runs; does not claim human review')
    p.add_argument('--review', help='JSON: claim_id, report_run_id, applicable_evidence_ids')
    p.add_argument('--healthy-report')
    p.add_argument('--fault-report')
    p.add_argument('--native-export', help='Directory containing native_receipt.json and the paired reports')
    p.add_argument('--shared-fft', action='store_true', help='Use the shared X/Y spectrum for native case postprocessing')
    p.add_argument('--matlab', default='matlab')
    p.add_argument('--timeout', type=float, default=3600, help='Per MATLAB process / MCP session timeout in seconds')
    p.add_argument('--out', help='New output directory; never overwrites a prior run')
    return p


def main(argv=None):
    p = parser()
    args = p.parse_args(argv)
    if not finite(args.timeout) or args.timeout <= 0:
        p.error('--timeout must be positive and finite')
    if args.command == 'run' and not args.out:
        p.error('run requires --out')
    try:
        if args.command == 'preflight':
            result = preflight(args, read_json(args.claim))
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result['ready'] else 2
        return execute(args)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f'Cannot start workflow ({type(error).__name__}); use a valid claim and a new output directory', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
