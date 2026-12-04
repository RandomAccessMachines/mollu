"""Independently check B274 phase, slot ordering and requested key caps."""

import base64
from fractions import Fraction
from hashlib import sha256
import json
from math import isclose, isfinite, sqrt
from pathlib import Path
import struct
import sys

from experiments.execution_provenance import require, strict_json
from experiments.replay_b254_native_four_key_fold import parse_hex


N = 8192
Q = (36028797017456641, 9007199253921793, 1099511922689)
P = 9007199252840449
GATE = Fraction(1, 2000)


def words(blob, fmt, count):
    values = list(struct.iter_unpack(fmt, base64.b64decode(blob, validate=True)))
    require(len(values) == count, "unexpected archived word count")
    return values


def support_and_order():
    subgroup = [pow(5, 1 << i, 2 * N) for i in range(4, 12)]
    for e in range(N):
        if e % 256 == 0:
            require(all(g * e % (2 * N) == e for g in subgroup), "retained coefficient missed the fixed subring")
        else:
            valuation = (e & -e).bit_length() - 1
            require(subgroup[7 - valuation] * e % (2 * N) == e + N, "trace orbit lacks the canceling sign")
    order = [4096 * (i // 16) + 256 * int(f"{i % 16:04b}"[::-1], 2) for i in range(32)]
    return order, set(subgroup)


def key_caps(raw, subgroup):
    for name in ("producer_key_union", "new_raised_keys"):
        for row in raw[name]:
            cap = row["q_level"]
            require(row["p_level"] == 0 and row["rows"] == cap + 1, "unexpected singleton key shape")
            require(row["expanded_coefficient_bytes"] == 16 * N * (cap + 1) * (cap + 2), "unexpected key array allocation")
    original = {r["galois_element"]: r["q_level"] for r in raw["producer_key_union"]}
    extra = {r["galois_element"]: r["q_level"] for r in raw["new_raised_keys"]}
    # One DFT factor has 16 diagonals and the stock split is 4 by 4.
    needed = subgroup | {pow(5, j, 2 * N) for j in (1, 2, 3, 4, 8, 12, 16)} | {2 * N - 1}
    require(extra == {g: 2 for g in needed if original.get(g, -1) < 2}, "raised key identity or cap differs")
    require(len(raw["new_raised_keys"]) == len(extra) == 12, "unexpected new key count")
    return {"raised_distinct_q2_consumers": len(needed), "additional_q2_objects": len(extra),
            "modeled_raised_expanded_coefficients": sum(r["expanded_coefficient_bytes"] for r in raw["new_raised_keys"]),
            "raised_seeded_native_bytes": sum(r["seeded_wire"]["native_bytes"] for r in raw["new_raised_keys"])}


def compare(arm, phase, order):
    q0, q1, q2 = Q
    k = q2 // 1024
    require(q2 - 1024*k == 1, "paid scale reduction changed")
    chart = arm["chart"]
    for level, meta in ((0, chart["metadata"]), (1, arm["residual"]["metadata"])):
        require((meta["n"], meta["slots"], meta["level"], meta["degree"], meta["log_rows"], meta["log_cols"]) ==
                (N, N//2, level, 1, 0, 12) and meta["is_batched"] and meta["is_ntt"] and not meta["is_montgomery"],
                "parent residual or chart representation changed")
    require(parse_hex(arm["residual"]["metadata"]["scale_hex"]) == 2**51, "parent residual scale changed")
    want_scale = 7 * Fraction(2**51 * k, q2)**2 * 2**19 / q1
    scale = parse_hex(chart["metadata"]["scale_hex"])
    require(abs(scale - want_scale) <= want_scale / 2**126, "actual chart scale differs from paid Q2 derivation")
    require(arm["q1_residual_retained_words"] == 4*N and arm["qualified"], "unqualified parent residual")
    require(chart["frame"]["sha256"] == phase["producer_energy_sha256"], "changed parent energy lineage")
    parent = [x for (x,) in words(chart["centered_coefficients_le"], "<q", N)]
    principal = [(2*x + q0//2) % q0 - q0//2 for x in parent]
    peak = max(map(abs, principal))
    require(peak == chart["strict_tag_centered_phase_peak"] and 8*peak < q0, "strict phase changed")
    require(principal[::256] == phase["incoming_principal"], "scout did not retain the converted chart phase")
    wraps = phase["integer_wraps"]
    lifted = [int(x) for x in phase["ideal_lifted_supported_coefficients"]]
    require(lifted == [r + w*q0 for r, w in zip(principal[::256], wraps, strict=True)], "integer carry identity failed")
    require(sum(abs(w) > 16 for w in wraps) == phase["wraps_outside_b272"], "dense carry gate differs")
    traced = [int(x) for x in phase["native_traced_all_coefficients"]]
    require(len(traced) == N and phase["cts_coefficient_indices"] == order, "unexpected sparse phase shape or packed order")
    require(phase["cts_output_scale_hex"] == "0x1p+52" and phase["cts_returned_log_slots"] == 4 and phase["passed"],
            "CtS return metadata or acceptance changed")
    active = max(abs(z-w) for z, w in zip(traced[::256], lifted, strict=True))
    off = max(abs(x) for i, x in enumerate(traced) if i % 256)
    for actual, name in ((active, "trace_supported_max_error_over_q0"), (off, "trace_off_support_max_over_q0")):
        require(Fraction(actual, q0) <= GATE and isclose(actual/q0, phase[name], rel_tol=0, abs_tol=1e-18), "Traced phase gate differs")
    ideal_error, trace_error = Fraction(0), Fraction(0)
    for i, (x, y) in enumerate(words(phase["cts_full_complex_words_le"], "<dd", N//2)):
        require(isfinite(x) and isfinite(y), "nonfinite CtS word")
        at = order[i % len(order)]
        r, j = Fraction(x), Fraction(y)
        ideal_error = max(ideal_error, (r-Fraction(lifted[at//256], q0))**2+j*j)
        trace_error = max(trace_error, (r-Fraction(traced[at], q0))**2+j*j)
    for actual, name in ((ideal_error, "cts_max_error_from_ideal_projected_lift"), (trace_error, "cts_max_error_from_native_trace")):
        require(actual <= GATE**2 and isclose(sqrt(actual), phase[name], rel_tol=0, abs_tol=2e-14), "packed CtS gate differs")
    return {"arm": arm["arm"], "dense_carry_range": [min(wraps), max(wraps)], "outside_16": sum(abs(w) > 16 for w in wraps),
            "packed_cts_vs_ideal_max": sqrt(ideal_error), "packed_cts_vs_trace_max": sqrt(trace_error)}


def replay(path):
    data = path.read_bytes()
    raw = strict_json(data)
    require(raw["schema"] == "mollu/b274/sparse-raised-phase/v1" and raw["status"] == "complete" and raw["accepted"],
            "missing complete accepted scout")
    require(raw["q"] == list(Q) and raw["p"] == [P], "ordered Q/P changed")
    order, subgroup = support_and_order()
    require(len(raw["producer_arms"]) == len(raw["phase_scout"]) == 2, "need both arms")
    return {"source": raw["source_revision"], "raw_sha256": sha256(data).hexdigest(),
            "inventory": key_caps(raw, subgroup), "arms": [compare(a, b, order)
            for a, b in zip(raw["producer_arms"], raw["phase_scout"], strict=True)]}


if __name__ == "__main__":
    print(json.dumps(replay(Path(sys.argv[1])), indent=2, sort_keys=True))
