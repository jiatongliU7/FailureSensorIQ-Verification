import sys,json
from pathlib import Path
import numpy as np
from scipy.io import loadmat
from scipy.signal import resample
from case_features import observe,compare,bandlimit
p=[Path(x) for x in sys.argv[1:4]];out=Path(sys.argv[4]);assert not out.exists()
suffix='.features_1k.json' if '--exact-clock' in sys.argv else '.features.json'
features=[json.loads(x.with_suffix(suffix).read_text()) for x in p]
r=compare(features)
d=loadmat(p[-1],simplify_cells=True,variable_names=['c','t','state','acceleration'])
t=d['t'];duration=t[-1]-t[0];fs=(len(t)-1)/duration;N=(len(t)-1)//2
zz=bandlimit(d['state'][:-1],fs,0,N/(2*duration));aa=bandlimit(d['acceleration'][:-1],fs,0,N/(2*duration))
z=resample(zz,N,axis=0);acc=resample(aa,N,axis=0);t2=np.linspace(0,duration,N+1)
lower=observe(d['c'],t2,np.vstack([z,z[0]]),np.vstack([acc,acc[0]]))
r['saving_difference']={k:abs(features[-1]['features'][k]-lower['features'][k]) for k in r['budget']}
r['combined_error']={k:r['adjacent_differences'][-1][k]+r['saving_difference'][k] for k in r['budget']}
r['passed']=all(r['combined_error'][k]<=v for k,v in r['budget'].items());r['lower_save_Hz']=N/duration
out.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n');sys.exit(0 if r['passed'] else 2)
