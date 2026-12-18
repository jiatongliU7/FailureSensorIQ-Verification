from pathlib import Path
import json, gzip
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection

root = Path(__file__).resolve().parent
base = root / "results"
rows = json.loads((base / "kernels.json").read_text())
assert len({r["input_sha256"] for r in rows}) == 1


def merge(k):
    spans = []
    for x in k:
        a, b = x["ts"], x["ts"] + x["dur"]
        if spans and spans[-1][1] >= a:
            spans[-1][1] = max(b, spans[-1][1])
        else:
            spans.append([a, b])
    return spans


def busy(k):
    return sum(b - a for a, b in merge(k)) / 1000


data = {}
stats = {}
for r in rows:
    name = f"{r['mode']}-{r['generated']}"
    path = base / name
    assert json.loads((path / "run.json").read_text()) == {
        k: v for k, v in r.items() if k not in ["kernel_busy_ms", "span_ms"]
    }
    (f,) = path.glob("*.pt.trace.json.gz")
    with gzip.open(f) as stream:
        events = json.load(stream)["traceEvents"]
    k = sorted(
        (x for x in events if x.get("cat") == "kernel" and x["dur"] > 0),
        key=lambda x: x["ts"],
    )
    assert abs(busy(k) - r["kernel_busy_ms"]) < 1e-5
    cuts = [i + 1 for i, x in enumerate(k) if x["name"] == "_post_update_kernel"]
    assert len(cuts) == r["generated"] and cuts[-1] == len(k)
    steps = [k[a:b] for a, b in zip([0] + cuts, cuts)]
    assert abs(sum(map(busy, steps)) - busy(k)) < 1e-5
    data[name] = steps
    stats[name] = dict(
        kernels=len(k),
        first_ms=busy(steps[0]),
        decode_ms=busy(k[cuts[0] :]),
        total_ms=busy(k),
        cached=r["cached"],
    )
for a, b in zip(rows[::2], rows[1::2]):
    print(
        "differing token positions (1-based)",
        [
            i
            for i, (x, y) in enumerate(zip(a["output_ids"], b["output_ids"]), 1)
            if x != y
        ],
    )
assert rows[2]["output_ids"][:47] == rows[3]["output_ids"][:47]
assert rows[2]["output_ids"][47] != rows[3]["output_ids"][47]
print(stats)
(root / "stages.json").write_text(json.dumps(stats, indent=2))
for mode in ("off", "on"):
    steps = data[mode + "-64"]
    print(
        mode,
        "matched first 47",
        sum(map(busy, steps[:47])),
        "decode 2–47",
        sum(map(busy, steps[1:47])),
    )
ink = "#122e49"
gray = "#466075"
green = "#007f76"
blue = "#41638b"
fig = plt.figure(figsize=(14, 7.8), facecolor="white")


def label(x, y, s, size=12, c=ink, w="normal", **kw):
    fig.text(x, y, s, fontsize=size, color=c, weight=w, **kw)


label(
    0.045,
    0.93,
    "Prefix caching cuts first-token work, but decoding still dominates",
    21,
    w="bold",
)
label(
    0.045,
    0.88,
    "NVIDIA L4   /   Qwen2.5-7B-Instruct BF16   /   OP05   /   576 of 636 input tokens reused   /   torch.profiler",
    13,
    gray,
)
for n, y, limit, ticks in [
    (1, 0.578, 180, [0, 30, 60, 90, 120, 150, 180]),
    (64, 0.228, 3800, [0, 500, 1000, 1500, 2000, 2500, 3000, 3500]),
]:
    title = "One output token" if n == 1 else "64 output tokens"
    label(0.045, y + 0.19, title, 16, w="bold")
    reduction = (
        1 - stats["on-" + str(n)]["total_ms"] / stats["off-" + str(n)]["total_ms"]
    )
    label(0.32, y + 0.19, f"{reduction:.2%} less GPU kernel time", 15, green, "bold")
    label(0.945, y + 0.19, "Kernel time", 11, gray, "bold", ha="right")
    ax = fig.add_axes([0.137, y, 0.683, 0.15])
    ax.set(xlim=(0, limit), ylim=(0, 2), yticks=[], xticks=ticks)
    ax.tick_params(axis="x", length=0, labelcolor=gray, labelsize=10)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.grid(axis="x", color="#dfe7ed", zorder=0)
    for i, mode in enumerate(["off", "on"]):
        name = mode + "-" + str(n)
        steps = data[name]
        t0 = steps[0][0]["ts"]
        cy = 1.49 - i
        label(0.045, y + 0.075 * cy - 0.006, "Cache " + mode.upper(), 12, ink, "bold")
        label(
            0.945,
            y + 0.075 * cy - 0.006,
            "{:,.2f} ms".format(stats[name]["total_ms"]),
            12,
            ink,
            "bold",
            ha="right",
        )
        for j, step in enumerate(steps):
            color = green if j == 0 else (blue if j % 2 else "#55799f")
            polys = []
            for a, b in merge(step):
                a, b = (a - t0) / 1000, (b - t0) / 1000
                polys.append(
                    [(a, cy - 0.29), (b, cy - 0.29), (b, cy + 0.29), (a, cy + 0.29)]
                )
            ax.add_collection(
                PolyCollection(
                    polys,
                    facecolors=color,
                    edgecolors="none",
                    antialiaseds=False,
                    zorder=3,
                )
            )
    ax.set_xlabel("Elapsed time from first CUDA kernel (ms)", color=gray, fontsize=10)
label(0.045, 0.124, "■  First step (prefill and sampling)", 12, green, "bold")
label(0.32, 0.124, "■  Decode steps 2–64", 12, blue, "bold")
label(
    0.045,
    0.067,
    "Bars show kernel activity on separate time scales. Totals exclude idle gaps and count overlapping kernels once.",
    11,
    gray,
)
label(
    0.045,
    0.032,
    "One trace per setting. The 64-token outputs match through token 47. GPU kernel times exclude network and client latency.",
    11,
    gray,
)
fig.savefig(root / "OP05-L4.png", dpi=200)
