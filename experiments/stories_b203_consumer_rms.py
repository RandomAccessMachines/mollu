"""Freeze and replay the B203 root-pair codec and disjoint trained inputs."""

import argparse
from fractions import Fraction as F
from pathlib import Path

import numpy as np
from numpy.polynomial.chebyshev import chebval

from experiments.capture_stories_ffn import CHECKPOINT_HASH
from experiments.replay_shared_weighted_projection import add, multiply
from experiments.stories_attention_successor import energy, guard_energies
from experiments.stories_b183_holdout import compare, digest, pack, pair_id, read, require
from experiments.stories_b202_factored_rms import ARCHIVES, loss, rms_arrays, trained_cut
from experiments.stories_first_layer_fit import layer_zero, silu
from experiments.stories_pair_layer import trained_weights
from experiments.stories_projection_ingress import BENCH, integer_dot, preparation

B202 = BENCH / "batch-202-factored-rms.json"
B202_SHA = "0aeac40353bec6a840d428ea005104276dc51022b7f8a0327d52a3b70a21ba05"
FILES = ARCHIVES | {
    "B089": BENCH / "batch-089-two-token-lut.json",
    "B132": BENCH / "batch-132-terminal-packed-attention-fixture.json",
    "B154": BENCH / "batch-154-projection-fixture.json",
    "B189": BENCH / "batch-189-mixed-fold-fixture.json",
}
SCHEMA = "mollu/batch-203/consumer-rms-fixture/v1"


def exact_polynomial(fit, head):
    center, radius = (F(fit[k][head]) for k in ("centers", "radii"))
    x = [-center/radius, 1/radius]
    cheb = [[F(1)], x]
    for _ in range(2, 9):
        cheb.append(add(multiply(x, [2*v for v in cheb[-1]]), [-v for v in cheb[-2]]))
    coeff = [F(v) for v in fit["coefficients"]]
    row = [*coeff[8*head:8*head+8], coeff[-1]*radius**8]
    out = [F(0)]
    for scale, term in zip(row, cheb, strict=True):
        out = add(out, [scale*v for v in term])
    return out


def pair_roots(roots):
    real = sorted(float(z.real) for z in roots if abs(z.imag) <= 1e-12)
    positive = sorted((z for z in roots if z.imag > 1e-12), key=lambda z: (z.real, z.imag))
    negative = [z for z in roots if z.imag < -1e-12]
    require(len(real) % 2 == 0 and len(negative) == len(positive), "unpaired roots")
    quadratics = [[(a+b)/2, -((a-b)/2)**2] for a, b in zip(real[::2], real[1::2], strict=True)]
    for root in positive:
        other = min(negative, key=lambda z: abs(z-root.conjugate()))
        require(abs(other-root.conjugate()) <= 1e-9, "conjugation mismatch")
        negative.remove(other)
        quadratics.append([float((root.real+other.real)/2), float(((root.imag-other.imag)/2)**2)])
    require(len(quadratics) == 4, "wrong quadratic count")
    return sorted(quadratics)


def factor_contract(fit, factors=None):
    leading = F(fit["coefficients"][-1])*128
    require(leading != 0, "expected nonzero leading term")
    sign = 1 if leading > 0 else -1
    kappa = abs(float(leading))**(1/8)
    if factors is None:
        factors = []
        for h in range(8):
            coeff = [sign*float(v)/kappa**k for k, v in enumerate(exact_polynomial(fit, h))]
            factors.append(pair_roots(np.roots(coeff[::-1])))
    bounds = []
    for h, row in enumerate(factors):
        poly = [F(sign)]
        for center, offset in row:
            k, m, b = F(kappa), F(center), F(offset)
            poly = multiply(poly, [m*m+b, -2*k*m, k*k])
        diff = [abs(a-b) for a, b in zip(poly, exact_polynomial(fit,h), strict=True)]
        bound = sum(v*F(1025,1024)**j for j,v in enumerate(diff))
        require(bound < F(1,1<<20), "reconstructed factor codec fails")
        bounds.append(str(bound))
    return {"kappa": kappa, "sign": sign, "quadratics": factors, "complex_disk_bound": bounds}


def fresh_rows(checkpoint, archive, model, raw, p15, layer):
    excluded = {pair_id(r["tokens"]) for r in [raw["B132"]["warmup"], *raw["B132"]["pairs"]]}
    excluded.update(pair_id(r["ingress"]["tokens"]) for k in ("holdout","B189") for c in raw[k]["cohorts"] for r in c["rows"])
    excluded.update(pair_id(pair) for pair in ((448,361),(0,380)))
    pool = [pid for k in range(256) if (pid := (20317+104729*k)%512**2) not in excluded]
    require(len(pool) == len(set(pool)), "duplicate proposed roster")
    i,j = np.divmod(pool,512)
    skip_all, _, _, _ = layer_zero(checkpoint.read_bytes())
    _, triples, projected, original_gains, original_words, _ = preparation(checkpoint)
    (query, previous, current), dot = integer_dot(np, triples, 20)
    values = np.rint(np.ldexp(projected,13)).astype(np.int64)
    w = dot[:,i,j]
    radii = np.array(archive["selected_ckks"]["radii"])
    gains = np.stack([chebval(x,c) for x,c in zip(w/(radii[:,None]*2**40),
                                               archive["selected_ckks"]["coefficients"], strict=True)])
    u,v = values[:,i,:]/8192, values[:,j,:]/8192
    by_head = (u+v)/2+gains[...,None]*(u-v)
    a,b = projected[:,i,:],projected[:,j,:]
    reference = ((a+b)/2+(original_gains[:,i,j,None]-.5)*(a-b)).sum(axis=0)
    fitted_projection = by_head.sum(axis=0)
    skip = skip_all[j]
    guards = np.stack(list(guard_energies(by_head,skip)),axis=1)
    inverses = chebval((guards-9/64)/(7/64),p15)
    residual, true_residual = skip+fitted_projection, skip+reference
    gamma = model["gamma"]
    norm, true_norm = gamma*residual*inverses[:,:1], gamma*true_residual/np.sqrt(energy(true_residual))[:,None]
    w1,w3,w2 = (model[n] for n in ("w1","w3","w2"))
    gate = norm @ w1.T / layer["gate_scale"]
    up = norm @ w3.T
    affine = gate+1j*layer["complex_step"]*up
    ffn = (chebval(affine,layer["antiderivative"]).imag/layer["complex_step"]) @ w2.T
    model_ffn = (silu(true_norm @ w1.T)*(true_norm @ w3.T)) @ w2.T
    layer_value, model_layer = residual+ffn, true_residual+model_ffn
    allowed = np.all(abs(w)<=radii[:,None]*2**40,axis=0) & (guards.min(axis=1)>1/32) & (guards.max(axis=1)<1/4)
    allowed &= ((abs(gate).max(axis=1)<=1) & (abs(up).max(axis=1)<=8) &
                (abs(fitted_projection-reference).max(axis=1)<=5e-4) & (abs(norm-true_norm).max(axis=1)<=2e-3))
    for out, target in ((ffn,model_ffn),(layer_value,model_layer)):
        allowed &= np.linalg.norm(out-target,axis=1) <= .15*np.maximum(np.linalg.norm(target,axis=1),2**-20)
    rows = []
    for k in np.flatnonzero(allowed)[:32]:
        a,b = int(i[k]),int(j[k])
        tokens = [a,b]
        rows.append({
            "ingress": {"tokens":tokens,"query_f20":query[:,b,:].tolist(),"previous_key_f20":previous[:,a,:].tolist(),
                        "current_key_f20":current[:,b,:].tolist(),"new_gap_f40":w[:,k].tolist()},
            "terminal":{"tokens":tokens,"u":values[:,a,:].tolist(),"v":values[:,b,:].tolist(),
                        "gap_words":original_words[:,a,b].tolist(),"real_target":reference[k].tolist()},
            "norm":{"tokens":tokens,"skip":skip[k].tolist(),"fitted_paired_energies":guards[k].tolist(),
                    "fitted_paired_inverses":inverses[k].tolist(),"fitted_residual":residual[k].tolist(),
                    "fitted_norm":norm[k].tolist(),"model_norm":true_norm[k].tolist()},
            "layer":{"tokens":tokens,"gate":gate[k].tolist(),"up":up[k].tolist(),"fitted_ffn":ffn[k].tolist(),
                     "model_ffn":model_ffn[k].tolist(),"fitted_layer":layer_value[k].tolist(),"model_layer":model_layer[k].tolist()},
        })
    require(len(rows)==32,"underfilled new admitted roster")
    return rows,{"candidates":len(pool),"control_admitted":int(allowed.sum())}


def build(checkpoint, stored_factors=None):
    require(digest(checkpoint)==CHECKPOINT_HASH and digest(B202)==B202_SHA,"changed fit or checkpoint")
    raw = {k: read(p) for k,p in FILES.items()}
    fit = read(B202)["fit"]
    model, weight_hash = trained_weights(checkpoint)
    rms, layer = raw["rms"], raw["layer"]
    require(weight_hash==layer["weight_blocks_sha256"],"changed model")
    fresh, audit = fresh_rows(checkpoint,raw["B089"],model,raw,rms["chebyshev"],layer)
    warmup = {k:raw[src]["warmup"] for k,src in [("ingress","B154"),("terminal","B132"),("norm","rms"),("layer","layer")]}
    holdout, = [c["rows"] for c in raw["holdout"]["cohorts"] if c["name"]=="holdout_b"]
    packet = {"holdout_b":holdout,"fresh":fresh}
    checks = {}
    for name, rows in {"warmup":[warmup],**packet}.items():
        coupled = [(r["norm"],r["layer"]) for r in rows]
        e, target = rms_arrays(coupled,rms["chebyshev"])
        y = loss(fit,e)
        check = trained_cut(coupled,y,rms,layer,model)
        p15 = trained_cut(coupled,target,rms,layer,model)
        require(p15["clear_output_gates_pass"],"unchanged clear control rejected")
        checks[name] = {"all_inverse_error":float(abs(y-target).max()),
                        "active_inverse_error":float(abs(y[:,0]-target[:,0]).max()),
                        "largest_inactive_inverse":float(abs(y[:,1:]).max()),**check}
    return {"schema":SCHEMA,"b202_sha256":B202_SHA,"checkpoint_sha256":CHECKPOINT_HASH,"weights_sha256":weight_hash,
            "bindings":{k:digest(p) for k,p in FILES.items()},"source_sha256":digest(Path(__file__)),"pool":audit,
            "factors":factor_contract(fit,stored_factors),"warmup":warmup,"packets":packet,"clear_checks":checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint",type=Path,required=True)
    parser.add_argument("--verify",type=Path)
    args = parser.parse_args()
    if args.verify:
        stored = read(args.verify)
        compare(stored,build(args.checkpoint,stored["factors"]["quadratics"]))
        print("B203 exact factor errors and checkpoint cohort replay passed")
    else:
        print(pack(build(args.checkpoint)),end="")


if __name__ == "__main__":
    main()
