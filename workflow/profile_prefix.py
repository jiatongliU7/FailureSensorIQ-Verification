"""Collect one isolated vLLM torch.profiler trace or compare all four cells."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def messages():
    sys.path.insert(0, str(ROOT / 'literature_agent'))
    from literature_agent.core import make_messages
    claim = json.loads((ROOT / 'workflow/op05_unbalance_archive.json').read_text())['literature_input']
    doc = json.loads((ROOT / 'workflow/corpus/unbalance_excerpt.jsonl').read_text())
    chat = make_messages(claim['claim'], claim['conditions'], [doc])
    data = json.loads(chat[-1]['content'])
    docs = data.pop('documents')
    chat[-1]['content'] = json.dumps(dict(documents=docs, **data), ensure_ascii=False)
    return chat


def collect(path, mode, count):
    import torch
    import vllm
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA GPU required')
    path.mkdir(parents=True, exist_ok=False)
    llm = vllm.LLM(model='Qwen/Qwen2.5-7B-Instruct', dtype='bfloat16',
                   enable_prefix_caching=mode == 'on', max_model_len=32768,
                   gpu_memory_utilization=0.92, max_num_batched_tokens=2048,
                   profiler_config=dict(profiler='torch', torch_profiler_dir=str(path.resolve()),
                                        torch_profiler_with_stack=False,
                                        torch_profiler_activities=['CPU', 'CUDA']))
    chat = messages()
    warm = json.loads(chat[-1]['content'])
    warm['claim'] = 'Does rotor unbalance change pump vibration?'
    prior = chat[:-1] + [dict(role='user', content=json.dumps(warm, ensure_ascii=False))]
    params = vllm.SamplingParams(temperature=0, max_tokens=count, ignore_eos=True)
    llm.chat(prior, params, use_tqdm=False)
    llm.start_profile()
    try:
        result, = llm.chat(chat, params, use_tqdm=False)
    finally:
        llm.stop_profile()
    hits = result.num_cached_tokens
    if hits is None or (hits > 0) != (mode == 'on') or len(result.outputs[0].token_ids) != count:
        raise RuntimeError(f'Unexpected prefix hits ({hits}) or generation length')
    meta = dict(mode=mode, generated=count, cached=hits, prompt=len(result.prompt_token_ids),
                input_sha256=hashlib.sha256(json.dumps(result.prompt_token_ids).encode()).hexdigest(),
                output_ids=list(result.outputs[0].token_ids), gpu=torch.cuda.get_device_name(),
                torch=torch.__version__, vllm=vllm.__version__)
    (path / 'run.json').write_text(json.dumps(meta, indent=2))


def timeline(path):
    traces = []
    for file in path.rglob('*.json*'):
        if file.name == 'run.json' or not file.name.endswith(('.json', '.json.gz')):
            continue
        with (gzip.open if file.suffix == '.gz' else open)(file, 'rt') as f:
            events = json.load(f).get('traceEvents', [])
        intervals = sorted((e['ts'], e['ts'] + e['dur']) for e in events
                           if e.get('cat') == 'kernel' and e.get('dur', 0) > 0)
        if intervals:
            traces.append(intervals)
    if len(traces) != 1:
        raise ValueError(f'Expected one CUDA worker trace in {path}, got {len(traces)}')
    merged = []
    for start, end in traces[0]:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(end, merged[-1][1])
        else:
            merged.append([start, end])
    zero = merged[0][0]
    return [((a-zero)/1000, (b-zero)/1000) for a, b in merged]


def compare(root):
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="410" font-family="sans-serif">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<text x="30" y="32" font-size="21">OP05 · CUDA kernel activity from first kernel (ms)</text>']
    rows = []
    for panel, count in enumerate((1, 64)):
        lanes = []
        for mode in ('off', 'on'):
            path = root / f'{mode}-{count}'
            meta = json.loads((path / 'run.json').read_text())
            if (meta['mode'], meta['generated']) != (mode, count):
                raise ValueError('Mislabeled trace')
            spans = timeline(path)
            lanes.append(spans)
            rows.append(dict(**meta, kernel_busy_ms=sum(b-a for a,b in spans), span_ms=spans[-1][1]))
        if rows[-1]['output_ids'] != rows[-2]['output_ids']:
            print(f'Warning: output IDs differ at length {count}')
        scale = max(lane[-1][1] for lane in lanes)
        top = 75 + 175*panel
        label = 'First token' if count == 1 else 'First token + 63 decode steps'
        svg.append(f'<text x="30" y="{top}" font-weight="bold">{label}</text>')
        for i in range(5):
            x = 125 + i*225
            svg.append(f'<text x="{x}" y="{top+110}" text-anchor="middle">{scale*i/4:.2f}</text>')
        for i, (mode, color) in enumerate([('OFF', '#52677c'), ('ON', '#007d70')]):
            y = top + 14 + i*38
            svg.append(f'<text x="30" y="{y+19}">{mode}</text>')
            svg.append(f'<rect x="125" y="{y}" width="900" height="25" fill="#edf2f7"/>')
            for a, b in lanes[i]:
                svg.append(f'<rect x="{125+900*a/scale}" y="{y}" width="{900*(b-a)/scale}" height="25" fill="{color}"/>')
    for key in ('input_sha256', 'gpu', 'torch', 'vllm'):
        if len({r[key] for r in rows}) != 1:
            raise ValueError(f'Mismatched {key}')
    (root / 'timeline.svg').write_text('\n'.join(svg + ['</svg>']))
    (root / 'kernels.json').write_text(json.dumps(rows, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('mode', choices=['off', 'on', 'compare'])
    parser.add_argument('tokens', type=int, choices=[1, 64], nargs='?')
    args = parser.parse_args()
    if args.mode == 'compare':
        compare(args.root)
    elif args.tokens:
        collect(args.root / f'{args.mode}-{args.tokens}', args.mode, args.tokens)
    else:
        parser.error('Supply generation length 1 or 64')
