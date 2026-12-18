"""Render the paper figure from the unchanged Prepare summary CSV."""
from pathlib import Path
import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
with (ROOT / "data" / "prepare-summary.csv").open(newline="") as stream:
    rows = sorted(csv.DictReader(stream), key=lambda row: int(row["workers"]))
workers = [int(row["workers"]) for row in rows]
median = [float(row["median_batch_seconds"]) for row in rows]
lower = [value - float(row["min_batch_seconds"]) for value, row in zip(median, rows)]
upper = [float(row["max_batch_seconds"]) - value for value, row in zip(median, rows)]

plt.rcParams.update({
    "font.family": "DejaVu Serif",
    "font.size": 9,
    "axes.labelsize": 9,
    "xtick.labelsize": 9,
    "ytick.labelsize": 8.5,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})
fig, ax = plt.subplots(figsize=(3.45, 2.25), layout="constrained")
positions = list(range(len(workers)))
bars = ax.bar(positions, median, width=0.57, color="#235da9",
              yerr=[lower, upper], capsize=3,
              error_kw={"linewidth": 0.9, "capthick": 0.9})
for pos, value, high in zip(positions, median, upper):
    ax.text(pos, value + high + 16, f"{value:.1f}",
            ha="center", va="bottom", fontsize=9)
ax.set_xticks(positions, workers)
ax.set_xlabel("Prepare client workers")
ax.set_ylabel("Batch wall time (s)")
ax.set_ylim(0, 740)
ax.set_yticks([0, 200, 400, 600])
ax.set_title("16 relations; median and min-max of 3 trials", fontsize=8)
ax.spines[["top", "right"]].set_visible(False)
ax.set_axisbelow(True)
ax.yaxis.grid(True, linewidth=0.45, alpha=0.25)
output = ROOT / "figures"
output.mkdir(exist_ok=True)
fig.savefig(output / "prepare-batch-time.pdf", bbox_inches="tight")
fig.savefig(output / "prepare-batch-time.png", dpi=180, bbox_inches="tight")
plt.close(fig)
print("Generated a paper-size vector figure from the unchanged source CSV.")
