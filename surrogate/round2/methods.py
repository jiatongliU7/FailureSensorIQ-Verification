"""Round 2 extensions. The direct network and interpolator are the unedited round-one implementations."""
import numpy as np
import torch
from data import scales
from models import MLP, fit, Interpolator, validation_score


def cross_fitted_residuals(data, ids):
    """No part of a held-out OP, including its baseline, appears in its interpolator."""
    rows=data['rows']
    groups=sorted({rows[i]['op'] for i in ids})
    residual=np.full_like(data['y'],np.nan)
    for op in groups:
        kept=[i for i in ids if rows[i]['op']!=op]
        held=[i for i in ids if rows[i]['op']==op]
        baseline=Interpolator(data,kept).predict(data['x'][held])
        residual[held]=data['y'][held]-baseline
    assert np.array_equal(np.isfinite(residual[ids]),np.isfinite(data['y'][ids]))
    return residual


def transform(data,ids,targets,log,ratio):
    y=targets[ids].copy()
    factors=np.zeros(targets.shape[1])
    if log:
        for j in range(y.shape[1]):
            a=np.abs(y[:,j])
            a=a[np.isfinite(a)&(a>0)]
            if len(a)<2:continue
            lo,hi=np.percentile(a,[5,95])
            if hi>=lo*ratio:
                factors[j]=np.median(a)
                y[:,j]=np.sign(y[:,j])*np.log1p(np.abs(y[:,j])/factors[j])
    nonhealthy=np.array([data['rows'][i]['fault_type']!='healthy' for i in ids])
    vals=y[nonhealthy]
    count=np.isfinite(vals).sum(axis=0)
    scale=np.sqrt(np.nansum(vals**2,axis=0)/np.maximum(count,1))
    scale=np.where((count>0)&(scale>0),scale,0.)
    return y,factors,scale


def invert(z,factors):
    use=factors>0
    pred=z.copy()
    if use.any():
        pred[:,use]=np.sign(z[:,use])*np.expm1(np.abs(z[:,use]))*factors[use]
    return pred


class Extension:
    def __init__(self,model,mean,std,scale,factors,base):
        self.model,self.mean,self.std,self.scale=model,mean,std,scale
        self.factors,self.base=factors,base

    def correction(self,x):
        with torch.inference_mode():
            z=torch.from_numpy(((x-self.mean)/self.std).astype('float32'))
            scaled=self.model(z).numpy().astype('float64')*self.scale
        return invert(scaled,self.factors)

    def predict(self,x):
        delta=self.correction(x)
        return delta if self.base is None else self.base.predict(x)+delta


class Partition:
    def __init__(self,data,ids,val,cfg):
        self.data,self.ids,self.val,self.cfg=data,ids,val,cfg
        self.base=Interpolator(data,ids)
        self.base_val=self.base.predict(data['x'][val]) if val else None
        self.residual=cross_fitted_residuals(data,ids)
        self.scale=scales(data,ids)
        self.targets={}
        for name in cfg['methods'][2:]:
            target=self.residual if name.startswith('residual') else data['y']
            self.targets[name]=transform(data,ids,target,name.endswith('_log'),cfg['transform']['minimum_p95_over_p05'])

    def train(self,name,hp,seed,epochs=None):
        data,ids,val,cfg=self.data,self.ids,self.val,self.cfg['training']
        if name=='mlp':
            return fit(data,ids,val,hp,seed,cfg,epochs=epochs)
        torch.manual_seed(seed)
        x=data['x']
        target,factors,scale=self.targets[name]
        mu=np.zeros(x.shape[1]);std=np.ones(x.shape[1])
        mu[-4:]=x[ids,-4:].mean(axis=0)
        std[-4:]=x[ids,-4:].std(axis=0)
        std[std==0]=1.
        model=MLP(x.shape[1],data['y'].shape[1],hp['width'])
        residual=name.startswith('residual')
        estimator=Extension(model,mu,std,scale,factors,self.base if residual else None)
        tx=torch.from_numpy(((x[ids]-mu)/std).astype('float32'))
        mask=np.isfinite(target)&(scale>0)
        tm=torch.from_numpy(mask.astype('float32'))
        ty=torch.from_numpy(np.nan_to_num(target/np.where(scale>0,scale,1.)).astype('float32'))
        counts=tm.sum(dim=0).clamp(min=1)
        opt=torch.optim.Adam(model.parameters(),lr=cfg['learning_rate'],weight_decay=hp['weight_decay'])
        best,when,curves=float('inf'),None,[]
        limit=epochs or cfg['epochs']
        for epoch in range(1,limit+1):
            opt.zero_grad(set_to_none=True)
            loss=(((model(tx)-ty)**2*tm).sum(dim=0)/counts).mean()
            loss.backward()
            opt.step()
            if epoch%cfg['validate_every']==0 or epoch==limit:
                score=None
                if val:
                    prediction=estimator.correction(x[val])
                    if residual:prediction+=self.base_val
                    score=validation_score(data,val,prediction,self.scale)
                    if score<best:best,when=score,epoch
                curves.append(dict(epoch=epoch,train_loss=float(loss.detach()),validation_score=score))
        if val:assert when is not None
        model.eval()
        # Selection uses the score/epoch only. No selection model is used for inference.
        return estimator,dict(validation_score=best if val else None,best_epoch=when or limit,curve=curves,
                              train_n=len(ids),val_n=len(val))
