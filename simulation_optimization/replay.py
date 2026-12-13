"""Independent replay of supplied 351-job trace. No solver execution."""

import csv
import math
import sys
from pathlib import Path


def read(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def dispatch(queue, n, gb):
    active = []
    pending = list(queue)
    now = 0.0
    while pending:
        count = len(active)
        heavy = sum(h for _, h in active)
        for i, r in enumerate(pending):
            h = int(r["heavy"])
            if (
                count < n
                and heavy + h <= 3
                and 10 + 4 * (count + 1) + 18 * (heavy + h) <= gb
            ):
                active.append((now + float(r["t"]), h))
                pending.pop(i)
                break
        else:
            if not active:
                raise ValueError("insufficient memory")
            now = min(x[0] for x in active)
            active = [x for x in active if x[0] > now]
    return max([now] + [x[0] for x in active])


def main(folder, out):
    folder = folder / "scheduling"
    timings = read(folder / "timings.csv")
    stages = read(folder / "stages.csv")
    assert len(timings) == len(stages) == 351
    lookup = {r["key"]: r for r in stages}
    for r in timings:
        assert math.isclose(
            float(r["t"]) * 3600,
            float(lookup[r["key"]]["total_worker_and_archive_s"]),
            abs_tol=0.001,
        )
    old, new = timings[:225], timings[225:]
    hist = {
        (r["fault_type"], r["op"]): float(r["t"])
        for r in old
        if r["batch"] == "NOM25" and r["severity"] == "3"
    }
    ref = {
        (r["workload"], int(r["workers"]), r["policy"]): float(r["replay_hours"])
        for r in read(folder / "comparison.csv")
    }
    rows = []
    for gb in [100, 64, 32]:
        for n in [1, 2, 4, 8]:
            for w, items in [("v1.10", old), ("V1.11-SEV-L1L2", new)]:
                D = lambda q: dispatch(q, n, gb)
                if items is old:
                    base = sum(
                        D([r for r in items if r["batch"] == b])
                        for b in ("NOM25", "ENV15", "ENV35")
                    )
                    times = {
                        "barriers": base,
                        "fifo": D(items),
                        "priority": D(sorted(items, key=lambda r: -int(r["heavy"]))),
                    }
                else:
                    gate = D(items[:1])
                    tail = items[1:]
                    base = gate + sum(
                        D(tail[i : i + n]) for i in range(0, len(tail), n)
                    )
                    times = {
                        "waves": base,
                        "fifo": gate + D(tail),
                        "priority": gate
                        + D(
                            sorted(tail, key=lambda r: -hist[r["fault_type"], r["op"]])
                        ),
                    }
                for k, h in times.items():
                    if gb == 100:
                        assert abs(h - ref[w, n, k]) < 0.00001
                    rows.append(
                        dict(
                            memory_GiB=gb,
                            workers=n,
                            series=w,
                            cases=len(items),
                            policy=k,
                            hours=h,
                            pct_vs_grouped=100 * (1 - h / base),
                            pct_vs_fifo=100 * (1 - h / times["fifo"]),
                        )
                    )
    out.mkdir(parents=True, exist_ok=True)
    with (out / "replay.csv").open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=rows[0])
        wr.writeheader()
        wr.writerows(rows)
    print("All 24 original scenarios reproduced. 48 additional memory scenarios.")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
