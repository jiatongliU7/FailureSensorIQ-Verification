"""Original state/contact/modal budgets; no scientific detector criteria."""
from pathlib import Path
import json,sys,math
import numpy as np
from scipy.io import loadmat
REG=Path(__file__).resolve().parents[2]/'config'
def compare(paths):
    p=json.loads((REG/'protocol.json').read_text());a=[loadmat(x,simplify_cells=True,variable_names=['t','state']) for x in paths]
    j=[json.loads(Path(x).with_suffix('.analysis.json').read_text()) for x in paths];pairs=[]
    for k in range(2):
        assert np.array_equal(a[k]['t'],a[k+1]['t']);dz=abs(a[k]['state']-a[k+1]['state'])
        displacement=float(dz[:,[0,1,4,5,8,9]].max());tilt=float(dz[:,[2,3,6,7]].max())
        contact=max(abs(x-y) for x,y in zip(j[k]['peaks']['station_contact_indent_m'],j[k+1]['peaks']['station_contact_indent_m']))
        mode=max(float(np.max(abs(np.array(x['fn_Hz'])-y['fn_Hz']))) for x,y in zip(j[k]['modal'],j[k+1]['modal']))
        pairs.append(dict(displacement_m=displacement,tilt_rad=tilt,contact_peak_m=contact,mode_Hz=mode))
    lim=dict(displacement_m=p['budgets']['displacement_error_m'],tilt_rad=p['budgets']['tilt_error_rad'],contact_peak_m=p['budgets']['contact_error_m'],mode_Hz=p['budgets']['modal_error_Hz'])
    order={k:(math.log2(pairs[0][k]/pairs[1][k]) if pairs[0][k]>0 and pairs[1][k]>0 else None) for k in lim}
    q=json.loads(Path(paths[-1]).with_suffix('.quadrature.json').read_text())['modal']
    cells=p['quadrature_cells'];quad_error=max(float(np.max(abs(np.array(next(x for x in q if x['cells']==cells[-1] and x['section']==section)['fn_Hz'])-next(x for x in q if x['cells']==cells[-2] and x['section']==section)['fn_Hz']))) for section in p['sections'])
    return dict(quadrature_error_Hz=quad_error,files=[str(x) for x in paths],differences=pairs,budgets=lim,observed_order=order,
        monotone_by_quantity={k:pairs[1][k]<=pairs[0][k] for k in lim},
        passed=all(pairs[1][k]<=lim[k] for k in lim) and quad_error<=p['budgets']['modal_error_Hz'],criterion='finest adjacent differences within unchanged absolute budgets; observed orders separately reported',
        scope='implementation states only; not all sensor features',threshold_comparison_executed=False)
if __name__=='__main__':
    paths=[Path(x) for x in sys.argv[1:4]];out=Path(sys.argv[4]);assert not out.exists();r=compare(paths);out.write_text(json.dumps(r,indent=2)+'\n');sys.exit(0 if r['passed'] else 2)
