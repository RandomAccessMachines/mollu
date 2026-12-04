"""Exact public mean/variance screen for B305 score recentering."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
from io import BytesIO
import json
from math import floor
from pathlib import Path
from zipfile import ZipFile

from experiments.replay_b303_ci_scale import scale_round
from experiments.stories_b301_full_occupancy_bgv import BENCH, CKKS_Q, MODEL, N, ROOT, pinned
from experiments.two_stage_digits import digest, first_values, second_values, symbols


STEM = "batch-305-ci-recenter"
SPEC = ROOT / "research/batches/305-ci-recenter-spec.md"
RECEIPT = BENCH / f"{STEM}-exact.json"
MULTIPLIERS = (96,112,128,144,160,166)
PUBLIC_DOMAIN = "mollu/b305/public-calibration/v1"


def rows(archive, model):
    raw = archive.read_bytes()
    assert sha256(raw).hexdigest() == model["dataset"]["archive_sha256"]
    with ZipFile(BytesIO(raw)) as z:
        training = [list(map(int,line.split(b","))) for line in z.read("optdigits.tra").splitlines()]
    assert len(training) == 3823 and all(len(x) == 65 and 0 <= x[-1] < 10 for x in training)
    calibration = training[::5]
    evidence = model["training"]
    assert len(calibration) == evidence["calibration_rows"] == 765
    assert digest(calibration) == evidence["calibration_rows_sha256"]
    alphabet = model["model"]["quantizer"]["alphabet_max"]
    training_panel = [symbols(calibration[i%len(calibration)][:64],alphabet) for i in range(N)]
    synthetic_panel = []
    for i in range(N):
        seed = sha256(PUBLIC_DOMAIN.encode()+i.to_bytes(8,"little")).digest()[:16]
        synthetic_panel.append(symbols([5*((byte>>s)&3) for byte in seed for s in (0,2,4,6)],alphabet))
    assert len(set(map(tuple, synthetic_panel))) == N
    assert not (set(map(tuple, training_panel)) & set(map(tuple, synthetic_panel)))
    return training_panel, synthetic_panel


def means_and_half_variances(panel, model):
    scores = [second_values(model["second"],first_values(model["first"],x)) for x in panel]
    means, half_variances = [], []
    for column in zip(*scores, strict=True):
        mean = F(sum(column),N)
        means.append(mean)
        half_variances.append((F(sum(x*x for x in column),N)-mean**2)/2)
    return means, half_variances


def nearest(x):
    return floor(x+F(1,2)) if x >= 0 else -nearest(-x)


def screen(centers, panels):
    q0,q1,q2 = CKKS_Q
    limit = F(3*q0,8)
    bounds = []
    for name, (means, vars2) in panels.items():
        dc2 = [(m-c)**2 for m,c in zip(means,centers,strict=True)]
        peak_dc, peak_nonconstant = max(dc2), max(vars2)
        bounds.append((name,peak_dc,peak_nonconstant,dc2.index(peak_dc),vars2.index(peak_nonconstant)))
    profile = []
    for multiplier in MULTIPLIERS:
        initial = F(multiplier*2**22)
        hidden = scale_round(scale_round(initial**2)/q2)
        final = scale_round(scale_round(hidden**2)/q1)
        fits = []
        for name, dc2, nonconstant2, dc_col, nonconstant_col in bounds:
            low, high = dc2*final**2, max(dc2,nonconstant2)*final**2
            fits.append({"name":name,"dc_witness_column":dc_col,"variance_witness_column":nonconstant_col,
                         "ideal_squared_lower":str(low),"ideal_squared_upper":str(high)})
        low = max(F(x["ideal_squared_lower"]) for x in fits)
        high = max(F(x["ideal_squared_upper"]) for x in fits)
        outcome = "outside" if low > limit**2 else "within" if high <= limit**2 else "inconclusive"
        profile.append({"multiplier":multiplier,"input_scale":str(initial),"hidden_scale":str(hidden),
                        "final_scale":str(final),"panels":fits,"ideal_outcome":outcome})
    return {"centers":centers,"roster":profile,"largest_ideal_within":max(
        (r["multiplier"] for r in profile if r["ideal_outcome"] == "within"),default=None)}


def replay(archive):
    model = pinned(MODEL)
    inputs = dict(zip(("training_calibration","synthetic_public"),rows(archive,model),strict=True))
    panels = {name:means_and_half_variances(x,model["model"]) for name,x in inputs.items()}
    old = model["output_envelope"]["centers"]
    a,b = (p[0] for p in panels.values())
    new = [nearest((u+v)/2) for u,v in zip(a,b,strict=True)]
    for u,v,c in zip(a,b,new,strict=True):
        cost = max(abs(u-c),abs(v-c))
        assert cost <= min(max(abs(u-y),abs(v-y)) for y in (c-1,c+1))
    return {"schema":"mollu/b305-ci-recenter-exact/v1","spec_sha256":sha256(SPEC.read_bytes()).hexdigest(),
            "model_sha256":MODEL[1],"archive_sha256":model["dataset"]["archive_sha256"],"q":list(CKKS_Q),
            "training_calibration_rows_sha256":model["training"]["calibration_rows_sha256"],
            "synthetic_public_domain":PUBLIC_DOMAIN,"slots":N,
            "public_panels":{name:{"feature_sha256":digest(inputs[name]),"means":list(map(str,m)),
                                   "half_variances":list(map(str,v))} for name,(m,v) in panels.items()},
            "profiles":{"original":screen(old,panels),"recentered":screen(new,panels)}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path,default=ROOT/".check/b040/optdigits.zip")
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(args.archive),indent=2,allow_nan=False)+"\n"
    if args.verify:
        assert RECEIPT.read_text() == result, "B305 exact receipt changed"
    else:
        print(result,end="")
