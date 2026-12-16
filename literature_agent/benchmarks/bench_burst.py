"""Offline burst of duplicate calls to a simulated, cacheable inference service."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import tempfile
from threading import Barrier
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, default=Path.cwd())
    args = parser.parse_args()
    sys.path.insert(0, str(args.package.resolve()))
    from literature_agent.models import CachedModel, Completion
    from literature_agent.storage import Store

    class Stub:
        model = identity = "offline-stub"

        def generate(self, messages, schema):
            time.sleep(0.25)
            return Completion("ok", {"input_tokens": 100})

    for i in range(3):
        barrier = Barrier(8, timeout=10)
        with tempfile.TemporaryDirectory() as folder:
            model = CachedModel(Stub(), Store(folder))

            def call(_):
                barrier.wait()
                return model.generate([{"role": "user", "content": "pump"}], {})

            with ThreadPoolExecutor(8) as pool:
                outputs = list(pool.map(call, range(8)))
            if any(r.text != "ok" for r in outputs):
                raise ValueError("Unexpected completion")
            print(
                "trial",
                i,
                "requests",
                len(outputs),
                "uncached",
                sum(not r.cached for r in outputs),
                "simulated input tokens",
                sum(r.usage["input_tokens"] for r in outputs),
            )


if __name__ == "__main__":
    main()
