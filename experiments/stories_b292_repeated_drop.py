"""Check the complete lift obstruction on the frozen finite roster and B291 basis."""

import argparse
from hashlib import sha256
import json
from math import prod
from pathlib import Path

from experiments.projected_trace_storage_screen import prime64

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/292-repeated-drop-spec.md"
B291 = ROOT / "benchmarks/batch-291-compact-factor.json"
RECEIPT = ROOT / "benchmarks/batch-292-repeated-drop.json"
B291_SHA = "cd47ba8e67eca7969b9c1df2d26517e6fef802043a3c357c2dfc9fb186edaff1"


def rounded(x, divisor):
    return (x+divisor//2)//divisor


def finite_lifts():
    cases = residue_count = lift_count = 0
    for d in range(2,14):
        den = d*d
        for m in range(d,28):
            step = d*m
            cases += 1
            residue_count += step
            lift_count += step*d
            floor_spacing, rem = divmod(m,d)
            for c in range(step):
                lifts = [c+j*step for j in range(d)]
                assert all(divmod(x,step) == (j,c) for j,x in enumerate(lifts))
                outputs = [rounded(x,den) for x in lifts]
                assert all(a < b for a,b in zip(outputs,outputs[1:]))
                assert outputs[-1]-outputs[0] < m
                assert len({v % m for v in outputs}) == d
                # A separate exact check of the circular spacing derived from the shift.
                cyclic = outputs[1:]+[rounded(c+d*step,den)]
                assert cyclic[-1] == outputs[0]+m
                assert all(floor_spacing <= b-a <= floor_spacing+bool(rem)
                           for a,b in zip(outputs,cyclic,strict=True))
    return {"ordered_parameter_pairs":cases,"original_residues":residue_count,
            "integer_lifts":lift_count,"min_d":2,"max_d":13,"max_M":27}


def b291_geometry():
    raw = B291.read_bytes()
    assert sha256(raw).hexdigest() == B291_SHA
    q = json.loads(raw)["seed"]["q"]
    d,m = q[13],prod(q[:13])
    assert len(q) == 15 and d == 86867969 and d % 32768 == 1 and prime64(d)
    assert 2 <= d <= m
    assert d*m >= d*d and (d-1)*d*m <= (m-1)*d*d
    return {"source_sha256":B291_SHA,"d_q13":d,"M_q0_through_q12":str(m),
            "original_phase_modulus":str(d*m),"repeated_divisor":d*d,
            "distinct_outputs_per_fixed_residue":d,
            "minimum_fixed_sidecar_bits_per_scalar_in_complete_phase_model":(d-1).bit_length(),
            "circular_gap_at_least_in_output_units":str(m//d)}


def component_witness():
    d,m = 17,97
    pairs = [(824,824),(-1,0)]
    residues = [sum(pair)%(d*m) for pair in pairs]
    answers = [sum(rounded(x,d*d) for x in pair)%m for pair in pairs]
    assert all(2*abs(x)<d*m for pair in pairs for x in pair)
    assert residues[0] == residues[1] == 1648
    assert answers == [6,0]
    return {"d":d,"M":m,"affine_secret":1,"centered_component_pairs":[list(pair) for pair in pairs],
            "same_original_phase_residue":residues[0],"componentwise_rounded_output_residues":answers}


def replay():
    return {"schema":"mollu/b292-repeated-drop/v1","spec_sha256":sha256(SPEC.read_bytes()).hexdigest(),
            "finite_roster":finite_lifts(),"b291":b291_geometry(),"component_witness":component_witness()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    result = replay()
    if args.verify:
        assert result == json.loads(RECEIPT.read_text()), "B292 repeated-drop receipt changed"
    else:
        print(json.dumps(result,indent=2,allow_nan=False))
