"""Presentation figures generated only from measured CSVs."""

import statistics
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from summarize import read

out = Path(sys.argv[1])
data = read(out / "summary.csv")
timeline = read(out / "timeline.csv")
ink = "#112f45"
teal = "#007766"
blue = "#396698"
grey = "#576c7b"
orange = "#bd5422"


def font(sz, b):
    for name in (
        ["arialbd.ttf", "DejaVuSans-Bold.ttf"] if b else ["arial.ttf", "DejaVuSans.ttf"]
    ):
        try:
            return ImageFont.truetype(name, sz)
        except OSError:
            pass
    return ImageFont.load_default(size=sz)


def label(x, y, s, sz=28, color=ink, b=False, anchor="la"):
    draw.text((x, y), s, font=font(sz, b), fill=color, anchor=anchor)


def canvas(section, title, sub):
    global im, draw
    im = Image.new("RGB", (1600, 900), "#f6f9fb")
    draw = ImageDraw.Draw(im)
    label(72, 51, "FAILURESENSORIQ    /    " + section, 23, teal, True)
    label(70, 108, title, 51, ink, True)
    label(72, 187, sub, 27, grey)


def finish(file, note):
    draw.line((72, 795, 1528, 795), fill="#c3d4dd", width=2)
    label(72, 822, note, 23, grey)
    im.save(out / file)


def get(n, p, m="scipy"):
    return next(
        r for r in data if (str(n), p, m) == (r["workers"], r["policy"], r["mode"])
    )


def med(r):
    return float(r["median_s"])


base = get(1, "serial", "numpy")
best = min(data, key=med)
names = {
    "size": "Size priority",
    "static": "Static blocks",
    "fifo": "Dynamic FIFO",
    "serial": "Serial",
}
canvas(
    "GCP  •  FOUR-CHANNEL ACCELERATION FFT",
    f"Fastest batch ran {med(base) / med(best):.2f}× faster than serial NumPy",
    "57 distinct cases   /   3 trials per setting   /   Median elapsed seconds with observed range",
)
settings = [("NumPy, serial", base), ("SciPy, serial", get(1, "serial"))] + [
    (names[k] + ", 8 processes", get(8, k)) for k in ["static", "fifo", "size"]
]
scale = 805 / max(float(r["max_s"]) for _, r in settings)
for j, (name, r) in enumerate(settings):
    y = 276 + j * 92
    v = med(r)
    label(72, y + 10, name, 27, ink, True)
    draw.rectangle((450, y, 450 + v * scale, y + 53), fill=teal if r == best else blue)
    l, h = [450 + scale * float(r[k]) for k in ["min_s", "max_s"]]
    draw.line((l, y + 27, h, y + 27), fill=ink, width=3)
    for t in [l, h]:
        draw.line((t, y + 16, t, y + 38), fill=ink, width=3)
    label(1300, y + 6, f"{v:.2f} s", 34, ink, True)
label(
    72,
    748,
    "Includes file reads, centering, FFT, validity checks, peak extraction and dispatch. Pool setup excluded.",
    24,
    grey,
)
finish(
    "performance.png",
    "GCP e2-standard-8   /   8 vCPUs, 32 GiB   /   Warm file cache   /   No MATLAB solver time included",
)
canvas(
    "GCP  •  PARALLEL SCALING",
    "How throughput changed with worker count",
    "Cases per second   /   SciPy FFT   /   Median of 3 measured runs   /   Same 57 inputs per run",
)
colors = {"static": blue, "fifo": teal, "size": orange}
for j, p in enumerate(colors):
    x = 250 + 420 * j
    draw.rectangle((x, 262, x + 29, 288), fill=colors[p])
    label(x + 44, 258, names[p], 26)
top = max(float(r["cases_s"]) for r in data)
for j, n in enumerate([1, 2, 4, 8]):
    x = 255 + 350 * j
    for k, p in enumerate(colors):
        r = get(n, p if n > 1 else "serial")
        v = float(r["cases_s"])
        y = 698 - v * 315 / top
        xx = x + (k - 1) * 88
        draw.rectangle((xx - 36, y, xx + 36, 698), fill=colors[p])
        label(xx, y - 34, f"{v:.1f}", 23, ink, True, "ma")
    label(
        x, 720, ("1 (serial)" if n == 1 else str(n) + " processes"), 26, ink, True, "ma"
    )
finish(
    "scaling.png",
    "The one-process reference is identical across policies. Each process runs one FFT thread.",
)
canvas(
    "GCP  •  TASK TIMELINE",
    "How the 57 files were distributed across workers",
    "Eight processes   /   Trial 1   /   Each block represents a file   /   Horizontal axis shows elapsed time",
)
groups = {
    p: [
        t
        for t in timeline
        if t["trial"] == "0" and t["workers"] == "8" and t["policy"] == p
    ]
    for p in colors
}
maxend = max(float(t["end"]) for g in groups.values() for t in g)
for j, (p, g) in enumerate(groups.items()):
    top = 264 + 164 * j
    end = max(float(t["end"]) for t in g)
    label(72, top + 28, names[p], 26, ink, True)
    label(72, top + 67, f"{end:.2f} s", 24, grey)
    for k, pid in enumerate(sorted(set(t["pid"] for t in g))):
        y = top + k * 16
        draw.rectangle((320, y, 1500, y + 12), fill="#e4edf2")
        for t in g:
            if t["pid"] == pid:
                x, z = [320 + 1180 * float(t[a]) / maxend for a in ["start", "end"]]
                draw.rectangle((x, y, max(x, z - 2), y + 12), fill=colors[p])
for i in range(6):
    label(320 + 236 * i, 751, f"{maxend * i / 5:.1f}s", 22, grey, False, "ma")
finish(
    "timeline.png",
    "Rows show process activity, not hardware CPU utilization. Gaps include dispatch time and waiting.",
)
env = read(out / "paired_envelope.csv")
ordered = sorted(env, key=lambda t: float(t["old_s"]))
ratios = [float(t["old_s"]) / float(t["shared_s"]) for t in ordered]
canvas(
    "GCP  •  STATION 1 ENVELOPE OPERATOR",
    f"Sharing one spectrum gave a {statistics.median(ratios):.2f}× median speedup",
    "57 pairs   /   Same X and Y outputs   /   Cases sorted by original elapsed time   /   Log scale",
)
import math

vals = [float(t[k]) for t in ordered for k in ("old_s", "shared_s")]
lo = math.floor(2 * math.log10(min(vals))) / 2
hi = math.ceil(2 * math.log10(max(vals))) / 2


def py(v):
    return 690 - 365 * (math.log10(v) - lo) / (hi - lo)


for j, k in enumerate(["Original", "Shared spectrum"]):
    xx = 480 + j * 330
    draw.ellipse((xx, 261, xx + 19, 280), fill=[blue, teal][j])
    label(xx + 32, 255, k, 25)
for i in range(int(2 * (hi - lo)) + 1):
    v = 10 ** (lo + 0.5 * i)
    y = py(v)
    draw.line((200, y, 1510, y), fill="#d3dfe5", width=2)
    label(172, y, f"{v:.2f} s", 22, grey, False, "rm")
for i, t in enumerate(ordered):
    x = 210 + 1290 * i / (len(ordered) - 1)
    y1, y2 = [py(float(t[k])) for k in ("old_s", "shared_s")]
    draw.line((x, y1, x, y2), fill="#91abb9", width=3)
    for y, col in [(y1, blue), (y2, teal)]:
        draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill=col)
    if i in (0, 9, 19, 29, 39, 49, 56):
        label(x, 715, str(i + 1), 23, grey, False, "ma")
finish(
    "envelope.png",
    "One pair per case on four workers. Fixed 140 Hz diagnostic search. Excludes file reads and physical simulation.",
)
