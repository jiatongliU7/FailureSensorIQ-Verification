import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from workflow.profile_prefix import compare, messages, timeline


class PrefixProfileTests(unittest.TestCase):
    def test_document_first(self):
        data = json.loads(messages()[-1]['content'])
        self.assertEqual(next(iter(data)), 'documents')
        self.assertIn('OP05', data['claim'])

    def test_compare_overlapping_kernels_and_idle_gap(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for mode in ('off', 'on'):
                for count in (1, 64):
                    path = root / f'{mode}-{count}'
                    path.mkdir()
                    meta = dict(mode=mode, generated=count, input_sha256='abc',
                                output_ids=[1]*count, gpu='test', torch='a', vllm='b')
                    (path / 'run.json').write_text(json.dumps(meta))
                    events = [dict(cat='kernel', ts=t, dur=1000) for t in (5100, 100, 600)]
                    events.append(dict(cat='cpu_op', ts=0, dur=9000))
                    with gzip.open(path / 'worker.pt.trace.json.gz', 'wt') as stream:
                        json.dump({'traceEvents': events}, stream)
            compare(root)
            rows = json.loads((root / 'kernels.json').read_text())
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows[0]['kernel_busy_ms'], 2.5)
            self.assertEqual(rows[0]['span_ms'], 6)
            self.assertTrue((root / 'timeline.svg').is_file())

    def test_missing_gpu_activity_fails(self):
        with TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                timeline(Path(directory))
