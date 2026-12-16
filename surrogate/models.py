"""Fixed interpolation baseline and a small, masked multi-output PyTorch MLP."""
import copy
import numpy as np
from scipy.spatial import Delaunay
import torch
from torch import nn

from data import FAULTS, scales


class Plane:
    """Piecewise affine surface; explicit affine extrapolation outside the convex hull."""
    def __init__(self, points, values):
        self.points = np.asarray(points, float) / np.array([30., 125000.])
        self.values = np.asarray(values, float)
        self.origin = self.points.mean(axis=0)
        _, sv, vt = np.linalg.svd(self.points-self.origin, full_matrices=False)
        self.basis = vt[:sum(sv>1e-12)].T
        self.coords = (self.points-self.origin)@self.basis
        self.dim = self.basis.shape[1]
        self.tri = Delaunay(self.coords) if self.dim==2 else None
        if self.dim==1:
            self.order = np.argsort(self.coords[:,0])

    def __call__(self, point):
        q = (np.asarray(point)/np.array([30.,125000.])-self.origin)@self.basis
        if self.dim==0:
            return float(self.values.mean())
        if self.dim==1:
            return linear(self.coords[self.order,0], self.values[self.order], q[0])
        simplex = int(self.tri.find_simplex(q))
        if simplex<0:
            centers = self.coords[self.tri.simplices].mean(axis=1)
            simplex = int(np.argmin(np.sum((centers-q)**2, axis=1)))
        transform = self.tri.transform[simplex]
        w = transform[:2]@(q-transform[2])
        return float(np.r_[w, 1-w.sum()]@self.values[self.tri.simplices[simplex]])


def linear(xs, ys, x):
    if len(xs)==1:
        return float(ys[0])
    j = int(np.clip(np.searchsorted(xs,x)-1, 0, len(xs)-2))
    return float(ys[j]+(x-xs[j])/(xs[j+1]-xs[j])*(ys[j+1]-ys[j]))


class Interpolator:
    def __init__(self, data, ids):
        self.n_outputs = len(data['keys'])
        self.surfaces = {}
        # Healthy delta=0 is an identity, and a severity anchor, not a fabricated simulation.
        assert any(data['rows'][i]['fault_type']=='healthy' for i in ids)
        groups = {}
        for i in ids:
            r = data['rows'][i]
            if r['fault_type']=='healthy':
                continue
            sev, omega, resistance, temp = data['x'][i,-4:]
            for j, value in enumerate(data['y'][i]):
                if np.isfinite(value):
                    groups.setdefault((r['fault_type'],j,temp,sev), []).append(([omega,resistance],value))
        for (f,j,t,s), pts in groups.items():
            plane = Plane([p[0] for p in pts], [p[1] for p in pts])
            self.surfaces.setdefault((f,j), {}).setdefault(t,{})[s] = plane

    def predict(self, x):
        out = np.full((len(x),self.n_outputs), np.nan)
        for k, row in enumerate(x):
            f = FAULTS[int(np.argmax(row[:len(FAULTS)]))]
            sev, w, resistance, temp = row[-4:]
            if f=='healthy':
                out[k] = 0.
                continue
            for j in range(self.n_outputs):
                temps = self.surfaces.get((f,j), {})
                vals = []
                for t in sorted(temps):
                    levels = sorted(temps[t])
                    vals.append(linear([0.]+levels, [0.]+[temps[t][s]([w,resistance]) for s in levels], sev))
                if vals:
                    out[k,j] = linear(sorted(temps), vals, temp)
        return out


class MLP(nn.Module):
    def __init__(self, n_inputs, n_outputs, width):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(n_inputs,width),nn.Tanh(),
                                 nn.Linear(width,width),nn.Tanh(),nn.Linear(width,n_outputs))

    def forward(self, x):
        # Exact healthy-minus-itself identity; fault one-hot and physical severity remain inputs.
        return self.net(x)*(1-x[:,0:1])


class Predictor:
    def __init__(self, model, mean, std, scale):
        self.model, self.mean, self.std, self.scale = model, mean, std, scale

    def predict(self, x):
        z = torch.from_numpy(((x-self.mean)/self.std).astype('float32'))
        with torch.inference_mode():
            return self.model(z).numpy().astype('float64')*self.scale


def fit(data, train, val, hp, seed, cfg, epochs=None):
    torch.manual_seed(seed)
    x, y = data['x'], data['y']
    mean, std = np.zeros(x.shape[1]), np.ones(x.shape[1])
    mean[-4:] = x[train,-4:].mean(axis=0)
    std[-4:] = x[train,-4:].std(axis=0)
    std[std==0] = 1.
    scale = scales(data,train)
    safe_scale = np.where(np.isfinite(scale),scale,1.)
    model = MLP(x.shape[1],y.shape[1],hp['width'])
    predictor = Predictor(model,mean,std,safe_scale)
    tx = torch.from_numpy(((x[train]-mean)/std).astype('float32'))
    mask = np.isfinite(y[train]) & np.isfinite(scale)
    tm = torch.from_numpy(mask.astype('float32'))
    ty = torch.from_numpy(np.nan_to_num(y[train]/safe_scale).astype('float32'))
    counts = tm.sum(dim=0).clamp(min=1)
    optimizer = torch.optim.Adam(model.parameters(),lr=cfg['learning_rate'],weight_decay=hp['weight_decay'])
    best, state, best_epoch, curve = float('inf'), None, None, []
    limit = epochs or cfg['epochs']
    for epoch in range(1,limit+1):
        optimizer.zero_grad(set_to_none=True)
        loss = (((model(tx)-ty)**2*tm).sum(dim=0)/counts).mean()
        loss.backward()
        optimizer.step()
        if epoch%cfg['validate_every']==0 or epoch==limit:
            score = validation_score(data,val,predictor.predict(x[val]),scale) if val else None
            curve.append(dict(epoch=epoch,train_loss=float(loss.detach()),validation_score=score))
            if score is not None and score<best:
                best, state, best_epoch = score, copy.deepcopy(model.state_dict()), epoch
    if val:
        if state is None:
            raise ValueError('Validation has no evaluable primary targets')
        model.load_state_dict(state)
    model.eval()
    return predictor, dict(validation_score=best if val else None,best_epoch=best_epoch or limit,curve=curve,
                          train_n=len(train), val_n=len(val), scale=scale.tolist())


def validation_score(data, ids, pred, scale):
    bysensor = {}
    good = np.array([data['rows'][i]['fault_type']!='healthy' for i in ids])
    for j,key in enumerate(data['keys']):
        if key not in data['primary'] or not np.isfinite(scale[j]):
            continue
        ok = good & np.isfinite(data['y'][ids,j]) & np.isfinite(pred[:,j])
        if ok.any():
            e = np.sqrt(np.mean(((pred[ok,j]-data['y'][ids,j][ok])/scale[j])**2))
            bysensor.setdefault(key[0],[]).append(e)
    return float(np.mean([np.mean(v) for v in bysensor.values()])) if bysensor else float('inf')
