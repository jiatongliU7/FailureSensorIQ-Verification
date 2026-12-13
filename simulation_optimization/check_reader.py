"""Optional local check against the reviewed, hash-pinned supplier reader."""

import csv
import importlib.util
import sys
from pathlib import Path

import numpy as np

from benchmark import digest, read, write

if __name__ == "__main__":
    folder = Path(sys.argv[1])
    out = Path(sys.argv[2])
    out.mkdir(exist_ok=True, parents=True)
    src = folder / "read_fft.py"
    if (
        digest(src)
        != "47c1a70bc001bf889ca1bb6de064a72c79d9f7ebd562c34c76ca58b15a638ff3"
    ):
        raise ValueError(
            "Reader changed. Review it before re-running this optional comparison."
        )
    spec = importlib.util.spec_from_file_location("reader", src)
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    result = []
    for j, r in enumerate(csv.DictReader((folder / "signals.csv").open())):
        p = (folder / r["path"]).resolve()
        assert p.is_relative_to(folder.resolve())
        r["file"] = str(p)
        a, x = read(r)
        b, y = reader.read_acceleration(p)
        assert np.array_equal(x, y) and a == b
        result.append(dict(id=j, fs=a, samples=x.shape[1], data_equal=True))
    assert len(result) == 58
    write(out / "reader_check.csv", result)
