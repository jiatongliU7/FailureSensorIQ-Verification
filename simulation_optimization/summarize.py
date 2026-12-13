import collections
import csv
import statistics
import sys
from pathlib import Path


def read(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def summary(out):
    checks = read(out / "validation.csv")
    runs = read(out / "runs.csv")
    tl = read(out / "timeline.csv")
    ids = {r["id"] for r in checks if r["primary"] == "1"}
    assert len(ids) == 57 and len(checks) == 58 and len(tl) == len(runs) * 57
    info = collections.defaultdict(list)
    for r in runs:
        subset = [
            t
            for t in tl
            if all(t[k] == r[k] for k in ("trial", "workers", "mode", "policy"))
        ]
        assert len(subset) == 57 and {t["id"] for t in subset} == ids
        info[r["workers"], r["mode"], r["policy"]].append(r)
    assert len(info) == 11 and len(set(map(len, info.values()))) == 1
    med = lambda rows, k: statistics.median(float(r[k]) for r in rows)
    base = med(info["1", "numpy", "serial"], "wall_s")
    rows = []
    for (n, mode, p), data in info.items():
        w = med(data, "wall_s")
        rows.append(
            dict(
                workers=n,
                mode=mode,
                policy=p,
                median_s=w,
                min_s=min(float(r["wall_s"]) for r in data),
                max_s=max(float(r["wall_s"]) for r in data),
                cases_s=57 / w,
                speedup=base / w,
                mean_cores_median=med(data, "cpu_cores"),
                median_peak_sum_RSS_MiB=med(data, "peak_sum_rss_mib"),
            )
        )
        print(n, mode, p, round(w, 3), round(base / w, 2))
    with (out / "summary.csv").open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=rows[0])
        wr.writeheader()
        wr.writerows(rows)
    print(
        "validation",
        sum(int(r["bins"]) for r in checks if r["primary"] == "1"),
        max(float(r["max_abs"]) for r in checks),
    )
    env = read(out / "paired_envelope.csv")
    assert len(env) == 57 and all(r["equal"] == "True" for r in env)
    print(
        "paired median",
        statistics.median(float(r["old_s"]) / float(r["shared_s"]) for r in env),
    )


if __name__ == "__main__":
    summary(Path(sys.argv[1]))
