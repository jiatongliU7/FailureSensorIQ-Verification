"""CLI entry point; legacy --claim/--corpus invocations are retained."""
import argparse
import json
from pathlib import Path
import sys
from .agent import LiteratureAgent
from .config import Settings


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if '--corpus' in argv:
        from .legacy import main as legacy_main
        return legacy_main(argv)
    parser = argparse.ArgumentParser(description='Literature search and evidence verification agent')
    parser.add_argument('--config', help='JSON config; paths resolve relative to its location')
    subs = parser.add_subparsers(dest='command', required=True)
    for name in ('verify', 'search'):
        p = subs.add_parser(name)
        p.add_argument('text', help='Precise claim or search query')
        if name == 'verify':
            for field in ('asset', 'fault', 'sensor', 'conditions', 'question-id'): p.add_argument('--' + field, default='')
            p.add_argument('--dry-run', action='store_true')
    for name in ('batch', 'evaluate'):
        p = subs.add_parser(name)
        p.add_argument('input', help='JSONL input file')
        p.add_argument('--dry-run', action='store_true')
    for name in ('requirements', 'prepare'):
        p = subs.add_parser(name)
        for field in ('asset', 'fault', 'sensor'):
            p.add_argument('--' + field, required=True)
        p.add_argument('--conditions', default='')
        p.add_argument('--question-id', default='')
        if name == 'prepare': p.add_argument('--dry-run', action='store_true')
    p = subs.add_parser('ingest')
    p.add_argument('input', help='Local PDF or UTF-8 text')
    p.add_argument('--output', required=True, help='JSONL output corpus (new file)')
    p.add_argument('--title', required=True)
    p.add_argument('--url', default='')
    p = subs.add_parser('trace')
    p.add_argument('run_id')
    for name in ('serve', 'mcp', 'doctor'): subs.add_parser(name)
    args = parser.parse_args(argv)
    try:
        cfg = Settings.load(args.config)
        if args.command == 'requirements':
            from .requirements import RequirementRegistry
            result = RequirementRegistry(cfg.requirements_path).plan({k: getattr(args, k) for k in ('asset', 'fault', 'sensor', 'conditions', 'question_id')})
        elif args.command == 'ingest':
            from .documents import document, pdf_document
            data = Path(args.input).read_bytes()
            if len(data) > cfg.max_pdf_bytes: raise ValueError('Input exceeds configured byte limit')
            doc = pdf_document(data, args.title, args.url, cfg.max_pdf_pages) if Path(args.input).suffix.lower() == '.pdf' else document(Path(args.input).stem, args.title, data.decode('utf-8'), url=args.url, text_source='provided_text')
            if not doc['sentences']: raise ValueError('Input has no extractable text')
            with Path(args.output).open('x', encoding='utf-8') as stream: stream.write(json.dumps(doc, ensure_ascii=False) + '\n')
            result = {'output': str(Path(args.output).resolve()), 'sentences': len(doc['sentences'])}
        else:
            agent = LiteratureAgent(cfg)
            if args.command == 'verify': result = agent.verify({k: getattr(args, k) for k in ('asset', 'fault', 'sensor', 'conditions', 'question_id')} | {'claim': args.text}, dry_run=args.dry_run)
            elif args.command == 'search': result = agent.search(args.text)
            elif args.command == 'prepare': result = agent.prepare_simulation({k: getattr(args, k) for k in ('asset', 'fault', 'sensor', 'conditions', 'question_id')}, dry_run=args.dry_run)
            elif args.command == 'trace': result = agent.store.events(args.run_id)
            elif args.command in ('batch', 'evaluate'):
                cases = [json.loads(line) for line in Path(args.input).read_text().splitlines() if line.strip()]
                if args.command == 'batch': result = agent.batch(cases, dry_run=args.dry_run)
                else:
                    from .evaluation import evaluate
                    result = evaluate(agent, cases, dry_run=args.dry_run)
            elif args.command == 'serve':
                from .api import serve
                print(f'Listening on {cfg.api_host}:{cfg.api_port}', file=sys.stderr)
                serve(agent)
                return 0
            elif args.command == 'mcp':
                from .mcp_server import create_mcp
                create_mcp(agent).run(transport='stdio')
                return 0
            else: result = {'configuration_valid': True, 'model_configured': agent.model is not None, 'sources': cfg.sources, 'note': 'Configuration check only; no model/network request made.'}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError, ImportError, KeyError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1
    except KeyboardInterrupt: return 130


if __name__ == '__main__': sys.exit(main())
