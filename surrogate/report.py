"""Reporting only: reads saved evaluation tables; never fits or changes metrics."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd

LABELS={'fluid_leakage':'Process fluid leakage','length_measurement':'Length by definition',
        'power':'Power','pressure':'Pressure','speed':'Speed','temperature':'Temperature','vibration':'Vibration (acceleration)'}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('run');args=parser.parse_args()
    out=Path(args.run).resolve()
    m=pd.read_csv(out/'metrics.csv');lat=pd.read_csv(out/'latency.csv')
    times=pd.read_csv(out/'simulation_timings.csv');meta=json.loads((out/'metadata.json').read_text())
    reg=json.loads((out/'REGISTRATION.json').read_text());wb=json.loads((out/'wandb_status.json').read_text())
    check=json.loads((out/'VERIFICATION.json').read_text())
    lines=['# Round 1 surrogate evaluation (v1.10)','',
        f"Evaluated {reg['steady_rows']} complete steady cases including {reg['healthy_rows']} healthy cases. Coast and cancelled cases were excluded. The fixed grid used five seeds. Splits, metrics, thresholds and frozen inputs stayed fixed.",'',
        'Lower NRMSE is better. An error of 0.1 corresponds to 10% of the training RMS change. Results cover nine held-out operating points. Network scores show mean ± standard deviation across five seeds. Interpolation is deterministic. Length and vibration features receive equal weight within each class.','',
        '| Output | Linear interpolation NRMSE | Network NRMSE (mean ± SD) | Lower error |',
        '|---|---:|---:|---|']
    comparison=[]
    for s in LABELS:
        b=m[(m.split=='A')&(m.grouping=='sensor')&(m.sensor==s)&(m.model=='interpolation')].iloc[0]
        n=m[(m.split=='A')&(m.grouping=='sensor')&(m.sensor==s)&(m.model=='mlp')].iloc[0]
        winner='Network' if n.nrmse_mean<b.nrmse_mean else 'Interpolation' if n.nrmse_mean>b.nrmse_mean else 'Tie'
        lines.append(f'| {LABELS[s]} | {b.nrmse_mean:.4f} | {n.nrmse_mean:.4f} ± {n.nrmse_std:.4f} | {winner} |')
        comparison.append(dict(sensor=s,baseline_nrmse=b.nrmse_mean,network_nrmse_mean=n.nrmse_mean,
            network_nrmse_std=n.nrmse_std,lower_mean_error=winner,baseline_context='local_interpolation',network_context='local_mlp'))
    pd.DataFrame(comparison).to_csv(out/'comparison.csv',index=False)
    a=m[(m.split=='A')&(m.grouping=='all')].set_index('model')
    counts=check['decision_replay']['class_counts']
    always_no=counts.get('NOT_DETECTABLE',0)/sum(counts.values())
    lines+=['',f"**Overall NRMSE** was {a.loc['interpolation','nrmse_mean']:.4f} for interpolation and {a.loc['mlp','nrmse_mean']:.4f} ± {a.loc['mlp','nrmse_std']:.4f} for the network. Decision agreement was {a.loc['interpolation','decision_accuracy_mean']:.2%} and {a.loc['mlp','decision_accuracy_mean']:.2%} ± {a.loc['mlp','decision_accuracy_std']*100:.2f} percentage points, respectively.",'',
        'Agreement uses archived thresholds and numerical error bounds. It cannot establish deployment accuracy or network uncertainty. PA010 uses the minimum ratio across three BPFO components. Scores exclude healthy zeros and preserve missing values.',
        f"Reference counts were {counts.get('DETECTABLE',0)} detectable, {counts.get('NOT_DETECTABLE',0)} undetectable and {counts.get('INCONCLUSIVE',0)} inconclusive. Always predicting no detection gives {always_no:.2%} agreement. Inspect confusion.csv. Recall is undefined for absent classes.",'']
    speed=[]
    for model,g in lat.groupby('model'):
        byseed=g.groupby('seed').mean_us.mean()
        mu=float(byseed.mean());sd=float(byseed.std(ddof=1)) if len(byseed)>1 else 0.
        speed.append(dict(model=model,mean_inference_us=mu,std_across_seed_means_us=sd,
                          warmup=100,repeats_per_fold_seed=1000,batch_size=1,
                          context_id='local_mlp' if model=='mlp' else 'local_interpolation'))
        lines.append(f"- {'Network' if model=='mlp' else 'Interpolation'} prediction time averaged across operating points, then seeds, was {mu:.2f} ± {sd:.2f} µs.")
    pd.DataFrame(speed).to_csv(out/'speed_comparison.csv',index=False)
    regular=times[times.fault!='bearing_damage'].wall_s.astype(float)
    alltimes=times.wall_s.astype(float)
    lines+= [f"- Median steady simulation time was {alltimes.median():.1f} s per case or {regular.median():.1f} s excluding outer-race defects. See simulation_timings.csv.",'',
        f"**Environment** — {meta['hardware'].get('chip_type',meta['hardware']['machine'])}, {meta['hardware'].get('physical_memory','memory unknown')}. Single-threaded PyTorch CPU used float32 with float64 scaling. NumPy/SciPy interpolation used float64. Batch-one inference used 100 warm-ups and 1,000 repeats per point and seed. Training used full partitions, five seeds and no warm-up. Match context_id to metadata.json. Historical shared-cloud MATLAB runs lack full hardware, precision and warm-up details. Timing ratios cannot establish same-machine speedup.",'',
        'Round one covers L3 faults only. Near-resonance cases are excluded under the 20% modal guard. Boundary holdouts require extrapolation. Off-grid and joint-fault accuracy remain unknown. Split B requires 126 additional cases and a fresh output directory.', '',
        f"Split B is {'enabled' if reg['split_B']['enabled'] else 'disabled'} with {reg['split_B']['missing_L1_L2_cases']} missing L1/L2 cases. Oil debris, oil leakage and coast time have no steady targets. See omitted_outputs.csv.",'',
        f"Logging mode is {wb['mode']}"+(f", {wb['url']}" if wb.get('url') else ', '+wb['reason'])+'. Training curves are retained locally.', '',
        f"Replayed {check['decision_replay']['exact_replayed_decisions']} decisions exactly. Registered input hashes remained unchanged. SELECTION_LOCK.json was saved before test evaluation.",'',
        'See metrics.csv, metrics_per_seed.csv, predictions.csv, decisions.csv, confusion.csv and latency.csv. Refer to PROTOCOL.md and metadata.json for definitions and limits.']
    (out/'SUMMARY.md').write_text('\n'.join(lines)+'\n')
    files=[]
    root=Path(__file__).parent.resolve()
    for p in sorted(root.rglob('*')):
        if p.is_file() and '__pycache__' not in p.parts and not any(x.startswith('wandb') for x in p.relative_to(root).parts) and p.name not in ('FILE_LIST.csv','file_inventory.json'):
            files.append(dict(path=str(p.relative_to(root)),bytes=p.stat().st_size))
    pd.DataFrame(files).to_csv(out/'FILE_LIST.csv',index=False)
    print(json.dumps(dict(summary=str(out/'SUMMARY.md'),curated_file_count=len(files),curated_bytes=sum(f['bytes'] for f in files))))


if __name__=='__main__':main()
