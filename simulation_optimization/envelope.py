"""Paired timing, station 1 X/Y on real acceleration, one diagnostic frequency as in unit test."""

import csv
import multiprocessing as mp
import statistics
import sys
from pathlib import Path

from benchmark import clock, read, write
import numpy as np

import original_features as old
import shared_features as new


def pair(r):
    fs, x = read(r)
    xy = np.ascontiguousarray(x[:2].T)

    def test(shared):
        t = clock()
        if shared:
            y, f, amp = new.envelope_peaks(xy, fs, 140.0)
            x = new.select_peaks(f, amp, 140.0, 0)
        else:
            y, _, _ = old.envelope_peaks(xy, fs, 140.0)
            x, _, _ = old.envelope_peaks(xy, fs, 140.0, axis=0)
        return x + y, clock() - t

    if r["id"] % 2:
        (a, v), (b, w) = test(False), test(True)
    else:
        (b, w), (a, v) = test(True), test(False)
    assert a == b
    return dict(
        id=r["id"], samples=r["fft_samples"], old_s=v, shared_s=w, equal=(a == b)
    )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    out = Path(sys.argv[2])
    out.mkdir(exist_ok=True, parents=True)
    rows = list(csv.DictReader((root / "signals.csv").open()))
    for j, r in enumerate(rows):
        p = (root / r["path"]).resolve()
        assert p.is_relative_to(root.resolve())
        r.update(id=j, file=str(p))
    jobs = [r for r in rows if r["primary_for_case"] == "1"]
    assert len(jobs) == 57
    with mp.get_context("spawn").Pool(4) as pool:
        data = list(pool.imap_unordered(pair, jobs))
    write(out / "paired_envelope.csv", sorted(data, key=lambda v: v["id"]))
    print(
        "median paired speedup",
        statistics.median(r["old_s"] / r["shared_s"] for r in data),
    )
