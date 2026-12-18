"""Paired warm OP05 latency with two dedicated OpenAI-compatible servers."""
import argparse
from statistics import mean

from . import run


def trial(root, mode, index, config):
    out = root / f'{index}-{mode}'
    args = run.parser().parse_args([
        'run', '--claim', str(run.ROOT / 'workflow/op05_unbalance_archive.json'),
        '--simulation', 'mcp', '--literature', 'live', '--review-policy', 'model',
        '--literature-config', str(config), '--out', str(out)])
    if run.execute(args):
        raise RuntimeError(f'Incomplete workflow, see {out}')
    summary = run.read_json(out / 'summary.json')
    report = run.read_json(out / 'literature.json')
    judgment = run.read_json(out / 'judgment.json')
    calls = report['model_calls']
    if [c['stage'] for c in calls] != ['extract', 'synthesize'] or any(c['cached'] for c in calls):
        raise RuntimeError('Expected two live calls')
    hits = [c['usage'].get('cached_tokens') for c in calls]
    if None in hits or (mode == 'off' and any(hits)) or (mode == 'on' and index and not sum(hits)):
        raise RuntimeError(f'Unverified prompt caching for {mode}: {hits}')
    return dict(pair=index, mode=mode, cached_tokens=hits,
                input_tokens=[c['usage']['input_tokens'] for c in calls],
                output_tokens=[c['usage']['output_tokens'] for c in calls],
                model_s=sum(c['seconds'] for c in calls),
                literature=judgment['literature']['verdict'],
                simulation=judgment['simulation']['verdict'],
                **{k: summary[k] for k in ('wall_s', 'literature_s', 'mcp_s', 'judge_s', 'final')})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', default='qwen')
    parser.add_argument('--off', default='http://127.0.0.1:18181/v1')
    parser.add_argument('--on', default='http://127.0.0.1:18182/v1')
    parser.add_argument('--pairs', type=int, default=4)
    parser.add_argument('--out', type=run.Path, required=True)
    args = parser.parse_args()
    if args.pairs < 1 or args.off == args.on:
        parser.error('Use distinct servers and at least one pair')
    args.out.mkdir(parents=True, exist_ok=False)
    cfg = run.read_json(run.ROOT / 'workflow/ollama.auto.json')
    cfg.pop('ollama_think')
    cfg.update(model_backend='openai_compatible', model=args.model, response_format='json_schema',
               model_extra=dict(temperature=0, max_tokens=2048, seed=42), model_cache=False, constrain_document_ids=True,
               corpus_paths=[str(run.ROOT / 'workflow/corpus/unbalance_excerpt.jsonl')])
    configs = {}
    for mode in ('off', 'on'):
        path = args.out / f'{mode}.json'
        run.write(path, dict(cfg, model_base_url=getattr(args, mode)))
        settings = run.literature_settings(path)
        if (settings.model_base_url, settings.model_backend, settings.model) != (
                getattr(args, mode), 'openai_compatible', args.model):
            parser.error('Remove conflicting LIT_MODEL environment overrides')
        configs[mode] = path
    rows = []
    for i in range(args.pairs + 1):
        for mode in (('off', 'on') if i % 2 else ('on', 'off')):
            row = trial(args.out, mode, i, configs[mode])
            if i:
                rows.append(row)
    means = {mode: mean(r['wall_s'] for r in rows if r['mode'] == mode) for mode in configs}
    result = dict(rows=rows, mean_s=means, speedup=means['off']/means['on'],
                  reduction_pct=100*(1-means['on']/means['off']),
                  same_decisions=all(all(r[k] == rows[0][k] for k in
                                         ('literature', 'simulation', 'final')) for r in rows))
    run.write(args.out / 'benchmark.json', result)
    print(means, result['speedup'])


if __name__ == '__main__':
    main()
