"""B193 finite weighted degree-31 minimax screen with exact dual replay."""

import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import platform
import warnings

import numpy as np
from numpy.polynomial.chebyshev import chebval, chebvander

from experiments.replay_attention_successor import key_shape
from experiments.stories_b183_holdout import compare, digest, pack, pair_id, read, require
from experiments.stories_projection_ingress import BENCH, integer_dot, preparation

BASE = Path(__file__).resolve()
CHECKPOINT = "b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696"
DEGREE, NCOEF = 31, 128
GATE, CAP = F(1, 2000), 1 << 20
PREC_INV, PREC_MAT = 32, 48
FILES = {
    name: BENCH / p for name, p in (
        ("B089", "batch-089-two-token-lut.json"),
        ("B132", "batch-132-terminal-packed-attention-fixture.json"),
        ("B154", "batch-154-projection-fixture.json"),
        ("B168", "batch-168-shared-weighted-comparison-raw.json"),
        ("B177", "batch-177-delayed-first-layer-diagnostic-raw.json"),
        ("B183", "batch-183-first-block-holdout-fixture.json"),
        ("B189", "batch-189-mixed-fold-fixture.json"),
    )
}
RECEIPT = BENCH / "batch-193-weighted-depth-five.json"


def odd_values(x):
    t, last = x, F(1)
    out = [t]
    for n in range(2, DEGREE+1):
        t, last = 2*x*t-last, t
        if n % 2:
            out.append(t)
    return out


def row_system(row, radii, basis_words):
    require(len(row["gap"]) == len(row["u"]) == len(row["v"]) == len(radii) == len(basis_words) == 8, "row shape")
    values = []
    for g, u, v, radius, basis in zip(row["gap"], row["u"], row["v"], radii, basis_words, strict=True):
        require(abs(g) <= basis and 0 < basis <= radius << 40, "row exceeds radius or basis")
        x = F(g, basis)
        d = F(u-v, 8192)
        values.extend(d*t for t in odd_values(x))
    binary64 = F(float.fromhex(row["target_binary64"]))
    b = binary64 - F(sum(row["u"])+sum(row["v"]), 16384)
    return values, b


def inverse_bound(pivots, inverse, radii, basis_words):
    """Prove an infinity-norm inverse bound from a rounded dyadic matrix."""
    unit = 1 << PREC_MAT
    lift = 1 << PREC_INV
    require(len(pivots) == len(inverse) == NCOEF and all(len(row) == NCOEF for row in inverse), "pivot dimensions")
    systems = [row_system(row, radii, basis_words) for row in pivots]
    a = [[round(x*unit) for x in row] for row, _ in systems]
    product = np.asarray(inverse, dtype=object) @ np.asarray(a, dtype=object)
    defect = max(sum(abs(int(product[i,j]) - (unit*lift if i==j else 0)) for j in range(NCOEF)) for i in range(NCOEF))
    norm_l = F(max(sum(abs(k) for k in row) for row in inverse), lift)
    # Nearest rounding perturbs each exact matrix entry by at most 1/(2*unit).
    norm_delta = F(defect, unit*lift) + norm_l*F(NCOEF, 2*unit)
    rhs = max(abs(b) for _, b in systems)
    return norm_delta, norm_l, rhs


def exact_dual(support, pivots, inverse, radii, basis_words):
    column_residual = [F(0)]*NCOEF
    rhs, weight = F(0), F(0)
    for row in support:
        a,b = row_system(row, radii, basis_words)
        lam = F(float.fromhex(row["lambda_binary64"]))
        weight += abs(lam)
        rhs += lam*b
        column_residual = [r+lam*x for r,x in zip(column_residual,a,strict=True)]
    require(weight > 0, "empty dual")
    rhs = abs(rhs)
    residual = sum(map(abs,column_residual))
    d,l,y = inverse_bound(pivots,inverse,radii,basis_words)
    no_cap = d<1
    coeff_cap = l*(y+GATE)/(1-d) if no_cap else F(CAP)
    gate_bound = (rhs-residual*coeff_cap)/weight
    # For unknown error t, B(t)=||L||(max|b|+t)/(1-d). Solve the
    # dual inequality for t to get an unconditional lower bound.
    c = l/(1-d) if no_cap else F(0)
    lower = (rhs-residual*c*y)/(weight+residual*c) if no_cap else gate_bound
    return {
        "dual_l1":str(weight), "dual_abs_rhs":str(rhs), "dual_column_residual_l1":str(residual),
        "inverse_defect_bound":str(d), "proposed_inverse_l1_row_max":str(l), "pivot_max_abs_rhs":str(y),
        "unbounded_coefficients":no_cap, "necessary_cap_under_gate":str(coeff_cap),
        "residual_bound_for_gate_feasible_coefficients":str(gate_bound), "minimax_lower_bound":str(lower),
        "minimax_lower_bound_floor_q48": (lower*(1<<48)).numerator//(lower*(1<<48)).denominator,
        "rejected": lower>GATE,
    }


def exact_pairs():
    """Small integer complex realification check; no key-switch noise model."""
    cases = 0
    for d in range(32):
        q = [((d+9)*i+7*d+i*i)%127-63 for i in range(8)]
        k = [((2*d+7)*i+8*d+2*i*i)%113-56 for i in range(8)]
        for sign in (-1,1):
            a,b = 0,0
            for i in range(0,8,2):
                x,y=q[i],sign*q[i+1]
                u,v=k[i],-sign*k[i+1]
                a += x*u-y*v
                b += x*v+y*u
            require(((a+a)//2,(b-b)) == (sum(x*y for x,y in zip(q,k,strict=True)),0), "paired realification")
            cases+=1
    return cases


def model_cost():
    stock = read(FILES["B168"])
    first = read(FILES["B177"])
    b168 = next(run for run in stock["draws"][0] if run["arm"]=="shared_weighted")
    b177 = next(run for run in first["runs"] if run["arm"]=="shared_weighted")
    def delta(n, high, low, gal):
        return key_shape(n,high,gal)[1]-key_shape(n,low,gal)[1]
    projection_save = delta(16384,7,6,False)+3*delta(16384,6,5,True)
    layer_save = delta(32768,19,18,False)+3*delta(32768,19,18,True)
    # Fold by 1024 still has Q11 in the RMS trace. Conjugation has a
    # Q12 residual consumer. The MLP Galois consumers execute at <=Q6.
    restore_dot_suffix = delta(32768,19,11,True)
    raise_conjugation = delta(32768,19,12,True)
    emitted = b177["galois_caps"]
    require(emitted[str(pow(5,1024,65536))]==19 and emitted["65535"]==12,"changed consumer ancestry")
    return {
        "B168_serialized_bytes":b168["key_bank"]["bytes"], "B168_paid_projection_cpu_ms":206.968,
        "B177_delayed_serialized_bytes":b177["key_bank"]["bytes"],
        "B177_composed_serialized_bytes": first["runs"][0]["key_bank"]["bytes"],
        "depth_five_weighted_products_after_gap":13, "depth_five_total_products":14, "B168_products":16,
        "B168_depth_five_serialized_forecast":b168["key_bank"]["bytes"]-projection_save,
        "B177_depth_five_serialized_forecast":b177["key_bank"]["bytes"]-layer_save,
        "paired_ingress_B168_key_saving_bytes":0, "paired_ingress_B177_key_saving_bytes":restore_dot_suffix-raise_conjugation,
        "paired_ingress_B177_serialized_forecast":b177["key_bank"]["bytes"]-(restore_dot_suffix-raise_conjugation),
        "paired_ingress_native_automorphisms":3,"paired_ingress_integer_fixtures":exact_pairs(),
    }


def equation_pool(checkpoint):
    _,triples,v,gain,_,_ = preparation(checkpoint)
    _,g = integer_dot(np,triples,20)
    f13 = np.rint(np.ldexp(v,13)).astype(np.int64)
    archives = {name:read(p) for name,p in FILES.items() if name in ("B089","B132","B154","B183","B189")}
    warm = archives["B154"]["warmup"]
    b132 = archives["B132"]
    wi,wj = warm["tokens"]
    target0 = (((v[:,wi]+v[:,wj])/2)+(gain[:,wi,wj,None]-.5)*(v[:,wi]-v[:,wj])).sum(axis=0)
    compare(warm["new_gap_f40"],g[:,wi,wj].tolist())
    compare(b132["warmup"]["u"],f13[:,wi].tolist())
    compare(b132["warmup"]["v"],f13[:,wj].tolist())
    compare(b132["warmup"]["real_target"],target0.tolist())
    seen = {pair_id(r["tokens"]) for r in [b132["warmup"],*b132["pairs"]]}
    for key in ("B183","B189"):
        seen.update(pair_id(r["ingress"]["tokens"]) for c in archives[key]["cohorts"] for r in c["rows"])
    seen.update((pair_id((448,361)),pair_id((0,380))))
    head=archives["B089"]["selected_ckks"]
    radii=np.asarray(head["radii"],dtype=np.int64)
    disjoint=lambda start,stop: [(193+104729*k)%512**2 for k in range(start,stop) if (193+104729*k)%512**2 not in seen]
    def traces(ids):
        i,j=np.divmod(ids,512)
        active=np.all(np.abs(g[:,i,j])<=radii[:,None]*2**40,axis=0)
        i,j,ids=i[active],j[active],np.asarray(ids)[active]
        a,b=v[:,i,:],v[:,j,:]
        u,w=f13[:,i,:],f13[:,j,:]
        target=((a+b)/2 + (gain[:,i,j,None]-.5)*(a-b)).sum(axis=0)
        return ids,g[:,i,j],u,w,target
    ids,words,u,v,out=traces(disjoint(0,4096))
    x=words/(radii[:,None]*2**40)
    d=(u-v)/8192
    mean=(u+v).sum(axis=0)/16384
    rhs=out-mean
    nominal=np.stack([chebval(z,p[:32]) for z,p in zip(x,head["coefficients"],strict=True)])
    deviation=np.abs((nominal[...,None]*d).sum(axis=0)-rhs)
    all_p,all_f=np.indices(deviation.shape)
    order=np.lexsort((all_f.ravel(),ids[all_p.ravel()],-deviation.ravel()))[:384]
    coords={(int(k)//64,int(k)%64) for k in order}
    selected=set(range(256))
    for col in words:
        for sign in (-1,1):
            selected.update(np.lexsort((ids,-sign*col))[:16])
    coords.update((int(i),j) for i in selected for j in (0,20,32,52))
    ordered=sorted(coords,key=lambda r:(ids[r[0]],r[1]))
    spline=chebvander(x,31)[:,:,1::2]
    matrix=np.asarray([(d[:,i,j,None]*spline[:,i,:]).reshape(-1) for i,j in ordered])
    target=np.asarray([rhs[i,j] for i,j in ordered])
    def record(k):
        i,j=ordered[k]
        p,q=divmod(int(ids[i]),512)
        return {"tokens":[p,q],"feature":j,"gap":words[:,i].tolist(),
                "u":u[:,i,j].tolist(),"v":v[:,i,j].tolist(),"target_binary64":float(out[i,j]).hex()}
    return radii.tolist(),ids,matrix,target,record,traces(disjoint(4096,4224))


def dilated_basis(records):
    # A positive change of variable in an odd degree-31 polynomial keeps its
    # function space. Use the observed public equation radii to condition it.
    words = np.asarray([row["gap"] for row in records], dtype=np.int64)
    differences = np.asarray([row["u"] for row in records])-np.asarray([row["v"] for row in records])
    basis = np.max(np.abs(words),axis=0)
    require(np.all(basis>0),"degenerate certificate basis")
    vandermonde = chebvander(words/basis,DEGREE)[:,:,1::2]
    matrix = (differences[:,:,None]*vandermonde/8192).reshape(-1,NCOEF)
    return basis.tolist(), matrix


def generate(checkpoint, solver_log=False):
    import scipy
    from scipy.linalg import qr
    from scipy.optimize import OptimizeWarning, linprog

    require(digest(checkpoint)==CHECKPOINT,"wrong checkpoint")
    radii,ids,_,b,record,holdout=equation_pool(checkpoint)
    basis_words,mat = dilated_basis([record(i) for i in range(len(b))])
    require(np.isfinite(mat).all() and np.isfinite(b).all(),"nonfinite minimax equations")
    nrows=len(b)
    constraints=np.column_stack([np.vstack([mat,-mat]),-np.ones(2*nrows)])
    objective=np.zeros(NCOEF+1)
    objective[-1]=1
    solver = "highs-ds"
    options = {
        "primal_feasibility_tolerance":1e-9, "dual_feasibility_tolerance":1e-9,
        "time_limit":90.0, "threads":1, "disp":solver_log,
    }
    with warnings.catch_warnings():
        # This option is passed through by SciPy to restrict the native HiGHS pool.
        warnings.filterwarnings("ignore", message=r"Unrecognized options detected: .*threads", category=OptimizeWarning)
        lp = linprog(objective, A_ub=constraints, b_ub=np.concatenate([b,-b]),
                     bounds=[(None,None)]*NCOEF+[(0,None)], method=solver, options=options)
    base = {
        "schema":"mollu/batch-193/weighted-depth-five/v1","checkpoint_sha256":CHECKPOINT,
        "source_sha256":digest(BASE),"archive_sha256":{n:digest(p) for n,p in FILES.items()},
        "versions":{"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__},
        "pairs":len(ids),"tested_feature_equations":nrows,"reserved_pairs":len(holdout[0]),"radii":radii,
        "basis_words":basis_words,
        "solver":{"method":solver,"options":options,"status":int(lp.status),"message":lp.message},"cost":model_cost(),
    }
    if not lp.success:
        base["decision"]="solver_unavailable"
        return base
    lam = lp.ineqlin.marginals[:nrows]-lp.ineqlin.marginals[nrows:]
    support = [{**record(k),"lambda_binary64":float(lam[k]).hex()} for k in range(nrows) if lam[k]!=0]
    _,_,p = qr(mat.T,pivoting=True,mode="economic")
    pivots = [record(int(k)) for k in p[:NCOEF]]
    try:
        approx = np.linalg.inv(mat[p[:NCOEF],:])
    except np.linalg.LinAlgError:
        approx = np.zeros((NCOEF,NCOEF))
    inverse = [[round(float(value)*(1<<PREC_INV)) for value in row] for row in approx]
    exact = exact_dual(support,pivots,inverse,radii,basis_words)
    base.update(solver_objective=float(lp.fun),support=support,pivots=pivots,inverse_q32=inverse,certified=exact,
                decision="reject" if exact["rejected"] else "unresolved")
    if not exact["rejected"]:
        ids,g,u,v,out = holdout
        predicted = np.stack([chebval(g[h]/basis_words[h],np.ravel(np.column_stack((np.zeros(16),lp.x[16*h:16*h+16]))))
                              for h in range(8)])
        projection=((u+v)/16384 + predicted[...,None]*(u-v)/8192).sum(axis=0)
        error=np.abs(projection-out)
        i,j=np.unravel_index(np.argmax(error),error.shape)
        base["holdout"]={"worst_tokens":list(divmod(int(ids[i]),512)),"feature":int(j),"max_error":float(error[i,j])}
        base["model_solution_binary64"]=[float(a).hex() for a in lp.x[:-1]]
    return base


def verify(path,checkpoint=None):
    data=read(path)
    require(data["schema"]=="mollu/batch-193/weighted-depth-five/v1" and data["checkpoint_sha256"]==CHECKPOINT and
            data["source_sha256"]==digest(BASE) and data["archive_sha256"]=={n:digest(p) for n,p in FILES.items()},"receipt integrity")
    require(data["cost"]==model_cost(),"changed paid comparison")
    require(data["radii"]==read(FILES["B089"])["selected_ckks"]["radii"],"changed public normalization")
    require("certified" in data and data["certified"]==exact_dual(data["support"],data["pivots"],data["inverse_q32"],
                                                               data["radii"],data["basis_words"]),
            "exact certificate replay")
    if checkpoint is not None:
        require(digest(checkpoint)==CHECKPOINT,"wrong checkpoint")
        radii,_,mat,_,record,_=equation_pool(checkpoint)
        equations={(*r["tokens"],r["feature"]):r for r in (record(i) for i in range(len(mat)))}
        basis,_ = dilated_basis(list(equations.values()))
        require(radii==data["radii"] and basis==data["basis_words"] and len(equations)==data["tested_feature_equations"],
                "selected equations or their normalization changed")
        for row in data["support"]+data["pivots"]:
            base=equations[(*row["tokens"],row["feature"])]
            for key,value in base.items():
                if key=="target_binary64":
                    require(abs(float.fromhex(value)-float.fromhex(row[key]))<=2e-11,"reference regeneration changed")
                else:
                    require(value==row[key],"actual integer dual fixture changed")
    require(data["decision"]==("reject" if data["certified"]["rejected"] else "unresolved"),"decision changed")
    return {"decision":data["decision"],"minimax_lower_bound_floor_q48":data["certified"]["minimax_lower_bound_floor_q48"],
            "unbounded_coefficients":data["certified"]["unbounded_coefficients"],"support_rows":len(data["support"]),
            "cost":data["cost"]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkpoint",type=Path)
    p.add_argument("--verify",type=Path)
    p.add_argument("--solver-log",action="store_true",help="include native HiGHS diagnostics before the JSON receipt")
    args=p.parse_args()
    if args.verify:
        print(pack(verify(args.verify,args.checkpoint)),end="")
    elif args.checkpoint:
        print(pack(generate(args.checkpoint,args.solver_log)),end="")
    else:
        p.error("provide a checkpoint or frozen receipt")


if __name__=="__main__":
    main()
