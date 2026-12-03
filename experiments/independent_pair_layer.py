"""Independent finite transformer-layer reference. All derived margins are binary64 observations."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
from random import Random
from struct import unpack_from
import sys

import numpy as np
from numpy.polynomial import chebyshev as cheb

ROOT = Path.cwd()
BENCH = ROOT / 'benchmarks'
BASE = BENCH / 'batch-170-residual-rms-fixture.json'
B054 = BENCH / 'batch-054-stories-ffn-transfer.json'
B074 = BENCH / 'batch-074-first-layer-refit.json'
B171 = BENCH / 'batch-171-shared-rms-diagnostic-raw.json'
PROFILES = ('B054_P8_real', 'B092_P8_real', 'B092_P8_complex_step', 'Prune_P14_real')
EPS = 1e-5


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def normalize(x, gamma):
    return x * gamma / np.sqrt(np.mean(x*x, axis=-1) + EPS)[..., None]


def rope(x):
    y = x.copy()
    theta = 10000.0 ** (-np.arange(0, x.shape[-1], 2)/x.shape[-1])
    y[...,::2] = x[...,::2] * np.cos(theta) - x[...,1::2] * np.sin(theta)
    y[...,1::2] = x[...,::2] * np.sin(theta) + x[...,1::2] * np.cos(theta)
    return y


def silu(x):
    return x/(1+np.exp(-x))


def profiles(checkpoint, calibration):
    data=checkpoint.read_bytes()
    assert sha256(data).hexdigest()==read(BASE)['checkpoint_sha256']
    n, hidden, layers, heads, kv, vocab, ctx = unpack_from('<7i',data)
    assert (n, hidden, layers, heads, kv, vocab, ctx) == (64,172,5,8,4,512,512)
    width = n//heads
    words = np.frombuffer(data, '<f4', offset=28).astype(np.float64)
    shapes = [(vocab,n),(layers,n),(layers,n,n),(layers,kv*width,n),(layers,kv*width,n),
              (layers,n,n),(layers,n),(layers,hidden,n),(layers,n,hidden),(layers,hidden,n)]
    cuts = np.cumsum([int(np.prod(shape)) for shape in shapes], dtype=np.int64)
    embed, gamma_a, wq, wk, wv, wo, gamma_mlp, wg, wd, wu = (
        block.reshape(shape) for block,shape in zip(np.split(words,cuts)[:-1],shapes,strict=True))
    norm=normalize(embed,gamma_a[0])
    qs=rope((norm @ wq[0].T).reshape(vocab,heads,width)) / np.sqrt(width)
    ks=(norm @ wk[0].T).reshape(vocab,kv,width).repeat(heads//kv,axis=1)
    rotated=rope(ks)
    value=(norm @ wv[0].T).reshape(vocab,kv,width).repeat(heads//kv,axis=1)
    value_projection=np.array([value[:,h,:] @ wo[0,:,h*width:(h+1)*width].T for h in range(heads)])
    prev=ks.transpose(1,0,2) @ qs.transpose(1,2,0)
    cur=np.sum(rotated*qs,axis=-1).T
    gains=1/(1+np.exp(-(prev-cur[:,None,:])))
    major=read(B074)['refit']
    old=read(B054)['profile']
    cal=read(calibration)
    assert cal['weights_sha256']==sha256(data).hexdigest()
    degree14=next(x for x in cal['approximation_candidates'] if x['candidate']=='normalize-and-square-balanced')
    domain=degree14['domains']['layer0.silu']
    radius=domain['max']
    assert domain['min']==-radius and degree14['fitted_degree_by_site']['layer0.silu']==14
    fitted14=cheb.chebinterpolate(lambda t:silu(radius*t)-radius*t/2,14)
    fitted14[1::2]=0
    fitted14[1]=radius/2
    return embed, gamma_mlp[0], wg[0], wu[0], wd[0], value_projection, gains, old, major, radius, fitted14


def scan(checkpoint, calibration):
    embed,gamma,wg,wu,wd,v,gain,older,fit,radius,c14=profiles(checkpoint,calibration)
    base=read(BASE)
    archive_rows=[base['warmup'],*base['pairs']]
    archive_map={tuple(row['tokens']):row for row in archive_rows}
    held=set()
    rng=Random(174)
    while len(held)<64:
        i,j=rng.randrange(512),rng.randrange(512)
        if (i,j) not in archive_map:
            held.add((i,j))
    raw=read(B171)
    max_backend=max(row[s]['checks']['normalized']['max_complex_error'] for row in raw['runs'] if row['arm']=='shared_weighted' for s in ('warmup','packet'))
    max_original=max(row[s]['checks']['model']['max_component_error'] for row in raw['runs'] if row['arm']=='shared_weighted' for s in ('warmup','packet'))

    def mlp(gs, ups):
        older_act = cheb.chebval(gs/older['gate_scale'],older['chosen']['chebyshev'])
        act=cheb.chebval(gs/fit['gate_scale'],fit['chebyshev'])
        step=cheb.chebval(gs/fit['gate_scale'] + 1j * fit['step'] * ups,fit['antiderivative']).imag/fit['step']
        act14=cheb.chebval(gs/radius,c14)
        return dict(zip(PROFILES, [older_act*ups,act*ups,step,act14*ups],strict=True))

    aggregate={label:{'max_error':0.0,'sum_squared_error':0.0,'over_2e_3':0,'pair':None,'component':None, 'worst_relative_ffn':0.0, 'worst_relative_layer':0.0,
        'relative_ffn_over_15pct':0, 'relative_layer_over_15pct':0} for label in PROFILES}
    total={'max_gate':0.0,'min_gate':0.0,'max_up_abs':0.0,'max_rms_abs':0.0,'max_ffn_abs':0.0,'max_layer_abs':0.0,
           'pairs_b054_gate_outside':0,'pairs_b092_gate_outside':0,'pairs_prune_gate_outside':0,'pairs_up_8_outside':0}
    captures={}
    domain_witnesses=[]
    total_ffn_squared=0.0
    total_layer_squared=0.0
    for i in range(0,512,8):
        j=np.arange(i,i+8)
        g=gain[:,j,:,None]
        projected=np.sum(v[:,None,:,:] + g*(v[:,j,None,:]-v[:,None,:,:]),axis=0)
        residual=projected+embed[None,:,:]
        nrm=normalize(residual,gamma)
        gt,up=nrm @ wg.T,nrm @ wu.T
        act=silu(gt)
        ffn=(act*up) @ wd.T
        approximations=mlp(gt,up)
        ffn_norm = np.linalg.norm(ffn,axis=-1)
        layer_norm = np.linalg.norm(ffn+residual,axis=-1)
        total_ffn_squared += float(np.sum(ffn_norm**2))
        total_layer_squared += float(np.sum(layer_norm**2))
        for slab, current, hidden in np.argwhere(np.abs(gt)>fit['gate_scale']):
            domain_witnesses.append({'tokens':[int(i+slab),int(current)], 'hidden':int(hidden),
                'gate':float(gt[slab,current,hidden]),'up':float(up[slab,current,hidden])})
        for name,data in approximations.items():
            err=np.abs(data @ wd.T-ffn)
            assert np.isfinite(err).all()
            idx=np.unravel_index(np.argmax(err),err.shape)
            a=aggregate[name]; peak=float(err[idx]); a['sum_squared_error']+=float(np.sum(err*err))
            a['over_2e_3']+=int(np.count_nonzero(err>2e-3))
            d = np.linalg.norm(err,axis=-1)
            for tag, denominator in [('ffn',ffn_norm),('layer',layer_norm)]:
                rel = d / np.maximum(denominator,2**-20)
                metric = f'worst_relative_{tag}'
                a[metric]=max(a[metric],float(np.max(rel)))
                a[f'relative_{tag}_over_15pct']+=int(np.count_nonzero(rel>0.15))
            if peak>a['max_error']:
                a['max_error']=peak; a['pair']=[i+int(idx[0]),int(idx[1])];a['component']=int(idx[2])
        total['max_gate']=max(total['max_gate'],float(gt.max()))
        total['min_gate']=min(total['min_gate'],float(gt.min()))
        for key,vec in [('max_up_abs',up),('max_rms_abs',nrm),('max_ffn_abs',ffn),('max_layer_abs',ffn+residual)]:
            total[key]=max(total[key],float(np.max(np.abs(vec))))
        for lim, label in [(5,'b054'),(5.5,'b092'),(radius,'prune')]:
            total[f'pairs_{label}_gate_outside']+=int(np.count_nonzero(np.max(np.abs(gt),axis=-1)>lim))
        total['pairs_up_8_outside']+=int(np.count_nonzero(np.max(np.abs(up),axis=-1)>8))
        for x,y in sorted(held|set(archive_map)):
            if not i<=x<i+8:
                continue
            a=x-i
            captures[x,y]=(nrm[a,y],residual[a,y],gt[a,y],up[a,y],ffn[a,y])

    max_deviations={name:0.0 for name in PROFILES}
    joined=[{'max_fitted_rms_difference':0.0,'max_original':0.0,'pair':None} for _ in PROFILES]
    records=[]
    for token,(z,r,g,u,d) in sorted(captures.items()):
        entry={'tokens':list(token),'max_gate':float(np.abs(g).max()),'max_up':float(np.abs(u).max())}
        for name,y in mlp(g,u).items():
            delta=y @ wd.T-d
            entry[name]=float(np.abs(delta).max())
            entry[name+'_relative_ffn']=float(np.linalg.norm(delta)/max(2**-20,np.linalg.norm(d)))
            entry[name+'_relative_layer']=float(np.linalg.norm(delta)/max(2**-20,np.linalg.norm(d+r)))
            if token in held:
                max_deviations[name]=max(max_deviations[name],entry[name])
        if token in archive_map:
            row=archive_map[token]
            assert np.max(np.abs(z-np.array(row['model_norm'])))<5e-14
            z_fit=np.array(row['fitted_norm']); r_fit=np.array(row['fitted_residual'])
            g_fit,u_fit=z_fit @ wg.T,z_fit @ wu.T
            for k,(name,y) in enumerate(mlp(g_fit,u_fit).items()):
                y_out=y @ wd.T+r_fit
                d_out=d+r
                worst=float(np.max(np.abs(y_out-d_out)))
                if worst>joined[k]['max_original']:
                    joined[k].update(max_original=worst,pair=list(token))
                joined[k]['max_fitted_rms_difference']=max(joined[k]['max_fitted_rms_difference'], float(np.max(np.abs(z_fit-z))))
            for delta,label in ((max_backend,'same_fitted_Z'),(max_original,'original_model_Z')):
                g_bound=np.sum(np.abs(wg),axis=1)*delta
                u_bound=np.sum(np.abs(wu),axis=1)*delta
                product=(np.abs(u)+u_bound)*(11/8)*g_bound+np.abs(silu(g))*u_bound
                entry[f'max_finite_absolute_envelope_{label}']=float(np.max(np.abs(wd) @ product))
        if token in held:
            records.append(entry)
    for a in aggregate.values():
        a['aggregate_relative_ffn']=float(np.sqrt(a['sum_squared_error']/total_ffn_squared))
        a['aggregate_relative_layer']=float(np.sqrt(a['sum_squared_error']/total_layer_squared))
    return {'checkpoint_sha256':digest(checkpoint),'calibration_sha256':digest(calibration),'b054_sha256':digest(B054),
            'b074_sha256':digest(B074),'b170_fixture_sha256':digest(BASE),'b171_sha256':digest(B171),
            'numpy':np.__version__,'python':platform.python_version(),'architecture':platform.machine(),
            'pairs':512**2,'components':512**2*64,'domains':{'B054':5,'B092':5.5,'Prune':radius},'total':total,
            'all_pairs':aggregate,'b092_domain_witnesses':domain_witnesses,'distinct_heldout_seed':174,'heldout':records,'heldout_max_error':max_deviations,
            'b170_archive_real_to_fitted_then_mlp':dict(zip(PROFILES,joined,strict=True)),
            'propagation_input_vectors':{'a_fitted_Z':max_backend,'a_model_Z':max_original,
              **{a:max(float(np.max(np.abs(wd) @ ((np.abs(u)+np.sum(np.abs(wu),axis=1)*eps)*(11/8)*np.sum(np.abs(wg),axis=1)*eps+np.abs(silu(g))*np.sum(np.abs(wu),axis=1)*eps))) for token,(z,r,g,u,d) in captures.items() if token in archive_map) for a,eps in [('fitted_Z_only',max_backend),('original_model_Z_only',max_original)]}}}


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--checkpoint',type=Path,required=True)
    p.add_argument('--calibration',type=Path,required=True)
    args=p.parse_args()
    print(json.dumps(scan(args.checkpoint,args.calibration),indent=2,allow_nan=False))
