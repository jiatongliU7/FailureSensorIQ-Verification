"""Benchmark the four-channel acceleration transform on the 57 primary pump records."""

import os

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
import argparse
import csv
import hashlib
import json
import math
import multiprocessing as mp
import platform
import random
import threading
import time
from pathlib import Path

import h5py
import numpy as np
import psutil
import scipy
from scipy import fft

clock = time.perf_counter


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(row):
    path = Path(row["file"])
    with h5py.File(path, "r") as f:
        if row["format"] == "mat":
            t = f["t"][0, :]
            fs = (len(t) - 1) / (t[-1] - t[0])
            a = f["acceleration"][4:8, :-1]
            loc = f["c/structure/bearingStations_m"][:].ravel()
            x = np.stack([v for s in loc for v in (a[0] + s * a[3], a[1] - s * a[2])])
        else:
            fs = float(f.attrs["actual_sample_rate_Hz"])
            schema = f.attrs["schema"]
            stop = {"nom-51k-antialias-v1": None, "full-saved-sensor-waveforms-v1": -1}[
                schema
            ]
            x = np.stack(
                [
                    f[f"vibration/station{i}_{k}_m_s2"][:stop]
                    for i in (1, 2)
                    for k in "xy"
                ]
            )
    assert x.shape == (4, int(row["fft_samples"])) and np.isfinite(x).all()
    assert np.isclose(fs, float(row["sample_rate_Hz"]), rtol=1e-7)
    return fs, x


def transform(x, mode):
    if mode == "numpy":
        return np.fft.rfft(x - x.mean(axis=1, keepdims=True), axis=1)
    x -= x.mean(axis=1, keepdims=True)
    return fft.rfft(x, axis=1, workers=1)


def verify(r):
    assert digest(Path(r["file"])) == r["sha256"]
    fs, x = read(r)
    a = transform(x, "numpy")
    b = transform(x, "scipy")
    err = float(np.max(np.abs(a - b)))
    assert np.isfinite(a).all() and np.isfinite(b).all()
    np.testing.assert_allclose(b, a, rtol=1e-10, atol=1e-10)
    return dict(
        id=r["id"],
        fs=float(fs),
        samples=x.shape[1],
        bins=a.size,
        max_abs=err,
        primary=r["primary_for_case"],
        exact=np.array_equal(a, b),
    )


def run_one(arg):
    r, mode = arg
    start = clock()
    cpu = time.process_time()
    fs, x = read(r)
    t1 = clock()
    a = transform(x, mode)
    assert np.isfinite(a).all()
    t2 = clock()
    # A compact, identical output for every method. No complex arrays cross processes.
    magnitude = np.abs(a)
    ids = np.argmax(magnitude[:, 1:], axis=1) + 1
    peaks = [
        (float(i * fs / x.shape[1]), float(magnitude[k, i])) for k, i in enumerate(ids)
    ]
    return dict(
        id=r["id"],
        pid=os.getpid(),
        start=start,
        end=clock(),
        read_s=t1 - start,
        fft_s=t2 - t1,
        cpu_s=time.process_time() - cpu,
        peaks=peaks,
    )


def run_chunk(group):
    return list(map(run_one, group))


def warm(_):
    fft.rfft(np.arange(4096.0))
    time.sleep(0.025)
    return os.getpid()


def write(out, rows):
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def estimate(r):
    n = int(r["fft_samples"])
    return n * math.log2(n)


def bench(pool, n, mode, policy, items, trial):
    q = list(items)
    if policy == "size":
        q.sort(key=lambda r: -estimate(r))
    args = [(r, mode) for r in q]
    proc = psutil.Process()
    members = [proc] + [p for p in proc.children() if p.name().startswith("python")]
    stop = threading.Event()
    mem = []

    def monitor():
        while not stop.is_set():
            mem.append(sum(p.memory_info().rss for p in members))
            stop.wait(0.05)

    thread = threading.Thread(target=monitor, daemon=True)
    thread.start()
    start = clock()
    try:
        if not pool:
            parts = run_chunk(args)
        elif policy == "static":
            chunks = [
                args[math.ceil(i * len(q) / n) : math.ceil((i + 1) * len(q) / n)]
                for i in range(n)
            ]
            parts = sum(pool.map(run_chunk, chunks, chunksize=1), [])
        else:
            parts = list(pool.imap_unordered(run_one, args, chunksize=1))
    finally:
        wall = clock() - start
        stop.set()
        thread.join()
    meta = dict(trial=trial, workers=n, mode=mode, policy=policy)
    for r in parts:
        r.update(meta)
        r["start"] -= start
        r["end"] -= start
    total = lambda k: sum(r[k] for r in parts)
    return dict(
        **meta,
        wall_s=wall,
        cases_s=len(parts) / wall,
        read_worker_s=total("read_s"),
        fft_worker_s=total("fft_s"),
        cpu_cores=total("cpu_s") / wall,
        peak_sum_rss_mib=max(mem, default=0) / 2**20,
    ), parts


def main():
    p = argparse.ArgumentParser()
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--repeats", type=int, default=3)
    a = p.parse_args()
    out = a.out
    out.mkdir(parents=True, exist_ok=False)
    rows = list(csv.DictReader((a.data / "signals.csv").open(encoding="utf8")))
    for i, r in enumerate(rows):
        path = (a.data / r["path"]).resolve()
        assert path.is_relative_to(a.data.resolve())
        r.update(id=i, file=str(path))
    prim = [r for r in rows if r["primary_for_case"] == "1"]
    assert len(rows) == 58 and len(prim) == len(set(r["case_id"] for r in prim)) == 57
    (extra,) = [r for r in rows if r["primary_for_case"] == "0"]
    (twin,) = [
        r
        for r in prim
        if r["case_id"] == extra["case_id"] and r["group"] == extra["group"]
    ]
    f, x = read(extra)
    g, y = read(twin)
    print("dual representation", f, g, x.shape, y.shape, flush=True)
    assert np.isclose(f, g) and x.shape == y.shape
    info = dict(
        python=platform.python_version(),
        numpy=np.__version__,
        scipy=scipy.__version__,
        h5py=h5py.__version__,
        cpus=os.cpu_count(),
        platform=platform.platform(),
        twin_max_abs=float(np.max(abs(x - y))),
        twin_exact=np.array_equal(x, y),
    )
    (out / "environment.json").write_text(json.dumps(info, indent=2))
    del x, y
    ctx = mp.get_context("spawn")
    with ctx.Pool(4) as pool:
        checks = pool.map(verify, rows, chunksize=1)
    write(out / "validation.csv", checks)
    print(
        "verified",
        len(checks),
        "max error",
        max(r["max_abs"] for r in checks),
        flush=True,
    )
    runs = []
    timeline = []
    reference = None
    for trial in range(a.repeats):
        for n in [1, 2, 4, 8] if trial % 2 == 0 else [8, 4, 2, 1]:
            settings = (
                [("numpy", "serial"), ("scipy", "serial")]
                if n == 1
                else [("scipy", s) for s in ("static", "fifo", "size")]
            )
            if trial:
                random.Random(101 + trial).shuffle(settings)
            t0 = clock()
            pool = ctx.Pool(n) if n > 1 else None
            try:
                if pool:
                    pool.map(warm, range(4 * n), chunksize=1)
                setup = clock() - t0
                for mode, policy in settings:
                    result, parts = bench(pool, n, mode, policy, prim, trial)
                    result["pool_setup_s"] = setup
                    peaks = {r["id"]: r.pop("peaks") for r in parts}
                    assert len(peaks) == len(prim)
                    if reference is None:
                        reference = peaks
                        (out / "peaks.json").write_text(json.dumps(peaks))
                    for i in peaks:
                        np.testing.assert_allclose(
                            peaks[i], reference[i], atol=1e-10, rtol=1e-10
                        )
                    runs.append(result)
                    timeline.extend(parts)
                    write(out / "runs.csv", runs)
                    write(out / "timeline.csv", timeline)
                    print(
                        trial, n, mode, policy, round(result["wall_s"], 3), flush=True
                    )
            finally:
                if pool:
                    pool.close()
                    pool.join()
    (out / "complete.txt").write_text(
        f"{len(runs)} runs, {len(timeline)} case executions"
    )


if __name__ == "__main__":
    main()
