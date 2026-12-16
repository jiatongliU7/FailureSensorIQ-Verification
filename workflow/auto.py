"""Portable unattended local Ollama/MCP integration; never resumes a literature report."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.parse import urlparse
from urllib.request import urlopen
from uuid import uuid4

from .run import literature_settings, main as run_workflow

ROOT = Path(__file__).resolve().parents[1]


def model_names(endpoint):
    with urlopen(endpoint.rstrip('/') + '/api/tags', timeout=3) as response:
        data = json.load(response)
    return {m['name'] for m in data['models']}


def ollama_binary():
    candidates = [os.environ.get('OLLAMA_EXECUTABLE'), shutil.which('ollama'),
                  str(ROOT / '.runtime/ollama/ollama'),
                  '/Applications/Ollama.app/Contents/Resources/ollama']
    return next((p for p in candidates if p and Path(p).is_file() and os.access(p, os.X_OK)), None)


def ensure_model(cfg):
    endpoint = cfg.model_base_url.rstrip('/')
    url = urlparse(endpoint)
    if cfg.model_backend != 'ollama' or url.scheme != 'http' or url.hostname not in ('127.0.0.1', 'localhost', '::1') or url.path not in ('', '/') or url.username or url.password or url.query or url.fragment:
        raise ValueError('Automatic launcher requires a local HTTP Ollama endpoint')
    binary = ollama_binary()
    env = dict(os.environ, OLLAMA_HOST=endpoint, OLLAMA_NO_CLOUD='1')
    local_models = ROOT / '.runtime/models'
    if local_models.is_dir() and binary == str(ROOT / '.runtime/ollama/ollama'):
        env.setdefault('OLLAMA_MODELS', str(local_models))
    try:
        names = model_names(endpoint)
    except (OSError, ValueError, KeyError):
        if not binary:
            raise RuntimeError('Install official Ollama (https://ollama.com/download), then rerun this command')
        runtime = ROOT / '.runtime'; runtime.mkdir(exist_ok=True)
        with (runtime / 'auto-ollama.log').open('ab') as log:
            server = subprocess.Popen([binary, 'serve'], env=env, stdin=subprocess.DEVNULL,
                                      stdout=log, stderr=log, start_new_session=True)
        for _ in range(60):
            try:
                names = model_names(endpoint)
                break
            except (OSError, ValueError, KeyError):
                if server.poll() is not None:
                    raise RuntimeError('Ollama failed to start; see .runtime/auto-ollama.log')
                time.sleep(.5)
        else:
            raise RuntimeError('Ollama startup timed out; see .runtime/auto-ollama.log')
    model = cfg.model if ':' in cfg.model else cfg.model + ':latest'
    if model not in names:
        if not binary:
            raise RuntimeError(f'Model missing; install Ollama CLI and pull {model}')
        print(f'First run: downloading Ollama model {model}', flush=True)
        subprocess.run([binary, 'pull', model], env=env, check=True)
        if model not in model_names(endpoint):
            raise RuntimeError('Model pull completed but requested model is unavailable')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--claim', default=str(ROOT / 'workflow/op05_unbalance_archive.json'))
    parser.add_argument('--config', default=str(ROOT / 'workflow/ollama.auto.json'))
    parser.add_argument('--out')
    args = parser.parse_args(argv)
    try:
        cfg = literature_settings(args.config)
        if cfg.model_cache:
            raise ValueError('Automatic fresh runs require model_cache=false in the config')
        ensure_model(cfg)
        output = args.out or str(ROOT / 'local_runs' / ('auto_' + uuid4().hex[:12]))
        print(f'Fresh literature model call + fast archived MCP. Output: {output}', flush=True)
        return run_workflow(['run', '--claim', args.claim, '--simulation', 'mcp',
                             '--literature', 'live', '--literature-config', args.config,
                             '--review-policy', 'model', '--out', output])
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f'Automatic workflow could not start ({type(error).__name__}): {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
