"""Produce review files from saved tables only. Does not load or run an estimator."""
import json
from pathlib import Path
import pandas as pd

here = Path(__file__).resolve().parent
out = here.parent / 'local_runs/v111_round2'
prev = out.parent / 'v110_round1'
def load(folder, name):
    return pd.read_csv(folder / name, float_precision='round_trip', low_memory=False)

old = load(prev, 'metrics.csv')
new = load(out, 'metrics.csv')
timings = load(prev, 'speed_comparison.csv').rename(columns={
    'mean_inference_us':'mean_us','std_across_seed_means_us':'seed_std_us'})
r1 = old.loc[old.grouping=='all'].merge(timings[['model','mean_us','seed_std_us']], on='model')
r2 = load(out, 'comparison.csv')
cols = ['split','model','nrmse_mean','nrmse_std','decision_accuracy_mean','decision_accuracy_std',
        'mean_us','seed_std_us','n_cases_per_seed','decision_n_per_seed','context_id','seed_count']
overall = pd.concat([r1[cols].assign(round=1),r2[cols].assign(round=2)],ignore_index=True)
sensors = pd.concat([frame.loc[frame.grouping=='sensor', [c for c in cols if not c.endswith('_us')]+['sensor']].assign(round=i)
                     for i,frame in enumerate([old,new],1)],ignore_index=True)
assert len(overall)==12 and len(sensors)==84
overall.to_csv(out/'round_comparison.csv',index=False)
sensors.to_csv(out/'sensor_comparison.csv',index=False)
counts = load(out,'detection_counts_25C.csv').fillna('—')
assert len(counts)==80 and counts.claim_id.nunique()==80
