"""Recompute the B276 native bridge/return/Trace/CtS error and bank evidence."""

import argparse
import base64
from fractions import Fraction as F
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from experiments.execution_provenance import is_digest, strict_json
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b263_paired_head import exact_fixture
from experiments.replay_b264_paired_chunk import Q, P, SLOTS, wire
from experiments.replay_b271_paid_scale import K, N, Q2, chart_errors, requirements, residual_errors, validate_key
from experiments.replay_b274_sparse_raised_phase import center
from experiments.stories_b219_small_field_receiver import fixture_bytes


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "benchmarks/batch-276-sparse-bridge-raw.json.gz"
SOURCE = "644a6c29f7873c1c2d2a3620c6f3e9f5176c709a"
GATE = F(1, 2000)


def signed_words(blob):
    raw = base64.b64decode(blob, validate=True)
    assert len(raw) == N * 8
    return [v for (v,) in struct.iter_unpack("<q", raw)]


def probe(scout, chart):
    assert scout["passed"] is True and "first_failure" not in scout
    assert scout["producer_energy_sha256"] == chart["frame"]["sha256"]
    q = Q[0]
    before = signed_words(chart["centered_coefficients_le"])
    dense = scout["dense_q0_centered_coefficients"]
    sparse = scout["sparse_q0_centered_coefficients"]
    assert len(dense) == len(sparse) == N and all(abs(x) <= q//2 for x in sparse)
    assert dense == [center(2*x, q) for x in before]
    assert dense[::256] == scout["dense_incoming_principal"] and sparse[::256] == scout["incoming_principal"]
    bridge = max(abs(a-b) for a, b in zip(dense,sparse,strict=True))

    lifted = list(map(int, scout["ideal_untraced_sparse_lift"]))
    returned = list(map(int, scout["native_untraced_dense_return"]))
    traced = list(map(int, scout["native_traced_all_coefficients"]))
    assert len(lifted) == len(returned) == len(traced) == N
    assert [center(y, q) for y in lifted] == sparse
    assert 2*max(map(abs,lifted)) <= 33*(q-1)+2
    assert [str(y) for y in lifted[::256]] == scout["ideal_lifted_supported_coefficients"]
    all_wraps = [(v - p)//q for v, p in zip(lifted, sparse, strict=True)]
    wraps = all_wraps[::256]
    assert max(map(abs, all_wraps)) <= 16
    assert wraps == scout["integer_wraps"] and max(map(abs, wraps)) <= 16 and scout["wraps_outside_b272"] == 0

    returned_err = max(abs(a-b) for a,b in zip(returned,lifted,strict=True))
    traced_err = max(abs(t - (returned[j] if j%256 == 0 else 0)) for j,t in enumerate(traced))
    supported = max(abs(a-b) for a,b in zip(traced[::256],lifted[::256],strict=True))
    off = max(abs(v) for j,v in enumerate(traced) if j % 256)
    phase = [bridge, returned_err, traced_err, supported, off]
    for err,k in zip(phase, ("dense_to_sparse_q0_error", "sparse_to_dense_q2_error", "trace_only_error",
                              "trace_supported_max_error_over_q0", "trace_off_support_max_over_q0"), strict=True):
        assert F(err, q) <= GATE and scout[k] == err/q

    assert scout["cts_returned_log_slots"] == 4 and scout["cts_output_scale_hex"] == "0x1p+52"
    order = [256 * int(f"{j%16:04b}"[::-1], 2) + 4096*(j//16) for j in range(32)]
    assert scout["cts_coefficient_indices"] == order
    raw = base64.b64decode(scout["cts_full_complex_words_le"], validate=True)
    assert len(raw) == 16*SLOTS
    errors = [F(0), F(0)]
    for i,(x,y) in enumerate(struct.iter_unpack("<dd", raw)):
        assert math.isfinite(x) and math.isfinite(y)
        j = order[i%32]
        for k, v in enumerate((traced[j],lifted[j])):
            errors[k] = max(errors[k], (F(x) - F(v,q))**2 + F(y)**2)
    assert max(errors) <= GATE**2
    complex_errors = list(map(math.sqrt, errors))
    assert all(abs(e-scout[k]) < 2e-14 for e,k in zip(complex_errors, ("cts_max_error_from_native_trace",
               "cts_max_error_from_ideal_projected_lift"), strict=True))
    return {"bridge_q0": bridge/q, "return_q2": returned_err/q, "trace_only": traced_err/q,
            "trace_supported": supported/q, "trace_off_support": off/q,
            "cts_to_actual_and_ideal": complex_errors, "carry_range": [min(wraps),max(wraps)],
            "full_sparse_lift_carry_range": [min(all_wraps),max(all_wraps)], "outside_b272": 0}


def replay(path):
    payload = path.read_bytes()
    raw = gzip.decompress(payload) if path.suffix == ".gz" else payload
    observed = strict_json(raw)
    assert observed["schema"] == "mollu/b276/native-sparse-bridge/v1" and observed["q"] == list(Q)+[Q2] and observed["p"] == [P]
    assert observed["source_revision"] == SOURCE and is_digest(observed["binary_sha256"])
    assert observed["status"] == "complete" and observed["accepted"] is True
    assert observed["sparse_weight"] == 32 and 0 <= observed["sparse_positive_count"] <= 32
    spec = ROOT / "research/batches/276-sparse-bridge-native-spec.md"
    reference = ROOT / "benchmarks/batch-170-residual-rms-fixture.json"
    fixture = fixture_bytes()
    assert sha256(spec.read_bytes()).hexdigest() == observed["spec_sha256"]
    assert sha256(reference.read_bytes()).hexdigest() == observed["b170_sha256"]
    assert sha256(fixture).hexdigest() == observed["fixture_sha256"]
    words, residual, energy = exact_fixture(strict_json(fixture), strict_json(reference.read_bytes()))
    assert words == observed["clear_f46_sha256"]
    assert abs(parse_hex(observed["native_cts_matrix_gain_hex"]) - F(2**52, Q[0])) < F(1, 2**54)

    seen = set()
    producer = [validate_key(k, seen) for k in observed["producer_key_union"]]
    b, c = (requirements(a)[0] for a in "BC")
    caps = {g: max(b.get(g, 0), c.get(g, 0)) for g in b.keys() | c.keys()}
    assert len(producer)==19 and caps=={g:l for g,l,_,_ in producer}
    raised = [validate_key(k, seen) for k in observed["new_raised_keys"]]
    needs = {pow(5, j, 2*N) for j in (1, 2, 3, 4, 8, 12, 16, 32, 64, 128, 256, 512, 1024, 2048)} | {2*N - 1}
    assert len(raised)==12 and {g for g,l,_,_ in raised if l==2}==needs - {g for g,l,_,_ in producer if l==2}
    assert sum(v for _,_,v,_ in producer)==7736576 and sum(v for _,_,v,_ in raised)==9440256
    bridge_bytes, bridge_expanded = 0, 0
    for key, cap, name in zip(observed["bridge_keys"], (0,2), ("dense_to_sparse_q0", "sparse_to_dense_q2"), strict=True):
        rows=cap+1
        moduli = (Q+(Q2,))[:rows]+(P,)
        assert (key["q_level"], key["p_level"], key["galois_element"], key["rows"]) == (cap,0,0,rows)
        poly = 16+8*len(moduli)
        base=16+8*rows
        header=base+32+rows*(8+poly)
        size=wire(key["seeded_wire"],name,moduli,rows,header,seen)
        coeff=2*(size-header)
        assert key["expanded_coefficient_bytes"]==coeff and key["expanded_native_bytes"]==coeff+base+rows*(8+2*poly)
        bridge_bytes += size
        bridge_expanded += coeff
    assert (bridge_bytes,bridge_expanded)==(917840,1835008)

    results={}
    for label, arm, scout in zip("BC", observed["producer_arms"], observed["phase_scout"], strict=True):
        assert label==arm["arm"] and arm["qualified"] is True
        res=residual_errors(arm["residual"],residual,label=="C",seen)
        chart=chart_errors(arm["chart"],[r[:32] for r in energy],label=="C",seen,F(2**51*K,Q2))
        assert [wire(f,f"request_{i}",Q+(Q2,),2,350,seen) for i,f in enumerate(arm["request"])]==[393566]*5
        results[label]={**probe(scout,arm["chart"]),"residual_model":res[1],"chart_model":chart["coefficient_prepared_model_max"][1]}
    return {"raw_sha256": sha256(raw).hexdigest(), "source_revision": SOURCE,
            "sparse_sample_weight": observed["sparse_weight"], "sparse_sample_positive_count": observed["sparse_positive_count"],
            "arms":results, "realized_additional_bridge_seeded_bytes": bridge_bytes,
            "realized_additional_bridge_expanded_coefficient_bytes": bridge_expanded,
            "total_issued_seeded_bytes": 7736576+9440256+bridge_bytes,
            "native_sparse_phase_decision": "pass_one_draw_no_evalmod"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, default=RAW, nargs="?")
    args = parser.parse_args()
    print(json.dumps(replay(args.raw), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
