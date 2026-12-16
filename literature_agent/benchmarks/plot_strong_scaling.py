"""Render measured scaling curves; optional Matplotlib, not needed by the agent."""
import argparse
import json
from pathlib import Path
import statistics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path, help='Directory containing runs.json')
    args = parser.parse_args()
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import ScalarFormatter

    data = json.loads((args.results / 'runs.json').read_text())
    fig, axes = plt.subplots(1, 3, figsize=(12.8, 4.6))
    fig.subplots_adjust(left=.065, right=.98, bottom=.26, top=.78, wspace=.34)
    fig.suptitle('80 independent relations: strong scaling', fontsize=17, weight='bold', y=.98)
    fig.text(.065, .90, 'CPU task scheduling  /  Three trials per configuration  /  Median with min–max ranges',
             fontsize=10, color='#52647c')
    for workload, label, color in [('scripted_io', 'Scripted I/O waits', '#007c91'),
                                   ('local_dry_run', 'Local dry-run', '#d17e21')]:
        rows = [r for r in data['runs'] if r['workload'] == workload]
        if not rows: continue
        workers = sorted({r['workers'] for r in rows})
        baseline = statistics.median(r['wall_s'] for r in rows if r['workers'] == 1)
        for axis, metric in zip(axes, ('wall', 'speedup', 'efficiency')):
            middle, lower, upper = [], [], []
            for count in workers:
                values = [r['wall_s'] for r in rows if r['workers'] == count]
                if metric != 'wall': values = [baseline / x for x in values]
                if metric == 'efficiency': values = [100 * x / count for x in values]
                median = statistics.median(values)
                middle.append(median); lower.append(median-min(values)); upper.append(max(values)-median)
            axis.errorbar(workers, middle, yerr=[lower, upper], color=color, marker='o',
                          capsize=3, linewidth=2, label=label)
    axes[0].set_yscale('log')
    axes[1].plot([1, 2, 4, 8], [1, 2, 4, 8], '--', color='#8a96a3', label='Ideal scaling')
    axes[2].axhline(100, ls='--', color='#8a96a3')
    axes[1].set_ylim(0, 8.7); axes[2].set_ylim(0, 115)
    for axis, title, ylabel in zip(axes,
        ('Batch time', 'Strong-scaling speedup', 'Parallel efficiency'),
        ('Seconds · log scale', 'S(p) = T(1) / T(p)', 'E(p) = S(p) / p · %')):
        axis.set_title(title, loc='left', weight='bold', fontsize=11)
        axis.set_xscale('log', base=2)
        axis.set_xticks([1, 2, 4, 8]); axis.xaxis.set_major_formatter(ScalarFormatter())
        axis.set_xlabel('Independent-run workers'); axis.set_ylabel(ylabel)
        axis.grid(alpha=.18); axis.spines[['top', 'right']].set_visible(False)
    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', bbox_to_anchor=(.5, .09), ncol=3, frameon=False)
    fig.text(.065, .035, 'Scripted I/O uses artificial search/model waits. No real model inference, external requests or MATLAB solver.',
             fontsize=9, color='#52647c')
    for extension in ('png', 'pdf'):
        fig.savefig(args.results / ('scaling.' + extension), dpi=180)
    plt.close(fig)


if __name__ == '__main__': main()
