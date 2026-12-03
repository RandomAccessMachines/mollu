"""Recompute the archived aligned, scalar, and packed gain input gates."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
from statistics import median

from experiments.replay_projection_ingress import F20, require
from experiments.stories_direct_gain_envelope import FIELD, TABLE_RADIUS, gain_table
from experiments.stories_nibble_table_fold import prime64
from experiments.stories_projection_ingress import BENCH, ROOT, digest


TURN = 1 << 64
F40 = 1 << 40
BUDGET = 1 << (104 - 13)
OLD_PACKING = "382df996e32dc8501796ccb1c0f6fe0bbd12126706aba409d91317cdd51a3224"
PRE_FUSION_FIX = "287c858c92e62ba48574ae5e03bcdff879551d0977a303fa6021251cc2b51856"


def load(name, historical_leaf=None):
    data = json.loads((BENCH / name).read_bytes(), parse_constant=lambda word: require(False, word))
    require(data["timing_eligibility"] == "diagnostic" and data["gomaxprocs"] == 2 and data["gogc"] == "100"
            and data["gomemlimit"] == "2000MiB" and len(data["binary_sha256"]) == 64
            and data["fixture_sha256"] == digest(F20) and data.get("stable", data.get("source_stable")), "native receipt binding")
    sources = ROOT / "experiments/quantized"
    for file, key in data["source_sha256"].items():
        expected = historical_leaf if file == "stories_packed_gain_ingress_test.go" and historical_leaf else digest(sources / file)
        require(expected == key, f"changed source {file}")
    return data


def center(x, q):
    z = x % q
    return z - q if 2 * z > q else z


def ternary_labels(n):
    return [s for a in range(128) if 16 * (s := sum(3**i for i in range(7) if (a >> i) & 1)) + 14 < n]


def check_labels(labels, log_n):
    n = 1 << log_n
    require(labels == ternary_labels(n), "changed no-wrap geometry")
    selected = set(labels)
    require(all(i == j or (i+j) % 2 or (i+j)//2 not in selected for i in labels for j in labels), "progression collision")


def check_profile(p, q1, aux, log_n):
    q, t, k, r = (p[x] for x in ("q0", "t", "k", "remainder"))
    require(q == k*t+r and 2*abs(r) < t and len({q, t, q1, aux}) == 4
            and all(x % (2 << log_n) == 1 and prime64(x) for x in (q, t, q1, aux)), "incorrect prime alignment")


def witness(p, w, multiplier, secret_l1):
    q, t, k, r, period = (p[x] for x in ("q0", "t", "k", "remainder", "logical_period_in_f40_words"))
    m, phi, converted = (w[x] for x in ("expected_f40", "physical_phase_q", "extracted_phase_word64"))
    e = center(phi - pow(t, -1, q) * multiplier * m, q)
    require(r % multiplier == 0 and e == w["signed_bgv_residual_q"], "physical phase residual")
    scale = -r // multiplier
    target_q = (scale * phi) % q
    require(target_q == (k*m+scale*e) % q, "aligned phase")
    err = abs(center(period*converted-TURN*m, TURN*period))
    require(str(err) == w["absolute_f40_error_times_2_64"], "logical gap error")
    require(2*abs(center(converted*q-TURN*target_q, q*TURN)) <= q*(1+secret_l1), "rounding and extraction error")
    return err


def fixture_job(fixture, job, section):
    p = fixture["warmup"] if section == "warmup" else fixture["pairs"][job//8]
    return p["new_gap_f40"][job%8]


def aligned(name, fixture, mode):
    raw = load(name)
    labels, lanes, log_n = raw["labels"], raw["lanes"], raw["log_n"]
    check_labels(labels, log_n)
    require(raw["mode"] == mode and raw["structural_gate"], "invalid aligned run")
    count = 1 if mode == "small" else 3
    order = ["wide_stock", "wide_aligned", "period64_aligned"]
    require(len(raw["draws"]) == count, "wrong aligned key draws")
    summary = {key: [] for key in order}
    for i, block in enumerate(raw["draws"]):
        require([x["parameters"]["profile"] for x in block] == order[i:] + order[:i], "aligned arm order")
        for arm in block:
            p = arm["parameters"]
            check_profile(p, raw["q1"], raw["p0"], log_n)
            for section in ("warmup", "packet"):
                s = arm[section]
                w = s["worst_phase_sample"]
                j = w["logical_job"]
                require(s["structural_gate"] and s["input_unchanged"] and s["exact_coefficient_mismatches"] == 0
                        and s["checked_coefficients"] == 8*lanes and s["virtual_lwe_samples"] == 8*lanes
                        and w["coefficient_index"] == 16*labels[j % len(labels)]+7
                        and w["expected_f40"] == fixture_job(fixture, j, section), "aligned packed input or exact output")
                err = witness(p, w, 1, arm["sampled_secret_l1"])
                require((err > BUDGET) == (s["phase_budget_violations"] > 0)
                        and (p["profile"] != "wide_stock" or err > BUDGET)
                        and (p["profile"] == "wide_stock" or err <= BUDGET), "observed phase gate")
                if section == "packet":
                    summary[p["profile"]].append([s["online_process_cpu_ns"], s["phase_budget_violations"], err])
    return {key: {"median_cpu_ns": median(r[0] for r in rows), "phase_misses": sum(r[1] for r in rows),
                  "peak_gap_error": str(Fraction(max(r[2] for r in rows), TURN*F40))} for key, rows in summary.items()}


def bridge(fixture):
    raw = load("batch-161-scalar-gain-raw.json")
    table = gain_table()

    def lookup(i):
        return table[TABLE_RADIUS+max(-TABLE_RADIUS, min(TABLE_RADIUS, i))]

    require(raw["lut_cells"] == 32768 and raw["source_n"] == 1024 and raw["glwe_n"] == 2048
            and raw["output_field"] == FIELD and len(raw["arms"]) == 2
            and raw["gain_table_sha256_i32le"] == json.loads((BENCH / "batch-158-direct-gain-envelope.json").read_text())["table_sha256_le_i32"], "scalar gate shape")
    rows = []
    for arm, gadget in zip(raw["arms"], ((11, 4), (8, 6)), strict=True):
        probes = arm["probes"]
        require((arm["base_log2"], arm["digits"]) == gadget and len(probes) == 4, "gadget envelope")
        for x in [arm["warmup"], *probes]:
            row = fixture["warmup"] if x["roster_row"] == -1 else fixture["pairs"][x["roster_row"]]
            w, addr = x["exact_gap_f40"], x["realized_rotation_address"]
            logical = (addr+16384) % 65536-32768
            lo, hi = [round(Fraction(w+s*(1 << 29), 1 << 30)) for s in (-1, 1)]
            want = lookup(addr % 32768 - 16384) * (1 if addr < 32768 else -1)
            output = x["pbs_output_phase"]
            require(row["tokens"] == x["tokens"] and row["new_gap_f40"][x["head"]] == w and 0 <= addr < 65536
                    and logical == x["logical_gain_index_f10"] and (lo, hi) == (x["admitted_min_index_f10"], x["admitted_max_index_f10"])
                    and (lo <= logical <= hi) == x["admitted_address"] and want == x["gain_at_realized_address"]
                    and (lookup(lo) <= want <= lookup(hi)) == x["gain_within_envelope"], "actual scalar lookup address")
            ideal = round(Fraction(want*TURN, FIELD))
            require(center(output-ideal, TURN) == x["pbs_centered_torus_residual"], "scalar return residual")
            guess = Fraction(FIELD*output, TURN)
            rounding = Fraction(FIELD*2049, 2*2305843009211596801)
            a, b = round(guess-rounding), round(guess+rounding)
            require(a == b and a % FIELD == x["returned_bgv_coefficient"]
                    and (a % FIELD == want % FIELD) == x["exact_local_bgv_return"], "scalar physical return")
        rows.append({"base_and_digits": list(gadget), "online_median_ns": median(x["online_process_cpu_ns"] for x in probes),
                     "address_misses": sum(not x["admitted_address"] for x in probes), "gain_misses": sum(not x["gain_within_envelope"] for x in probes),
                     "return_misses": sum(not x["exact_local_bgv_return"] for x in probes), "key_bytes": arm["blind_rotation_key"]["serialized_bytes"]})
    return rows


def packed(name, fixture, historical_leaf, failing=(), required_mode=None):
    raw = load(name, historical_leaf)
    if required_mode is not None:
        require(raw["mode"] == required_mode, "wrong packed comparison mode")
    labels, n, lanes = raw["labels"], 1 << raw["log_n"], raw["lanes"]
    check_labels(labels, raw["log_n"])
    p = raw["profile"]
    check_profile(p, raw["q1"], raw["p0"], raw["log_n"])
    require(raw["galois"] in ([1+n, 1+n//2], [1+n, 1+n//2, 1+n//4]), "trace geometry")
    mult = {"separate": 1, "trace8": 8, "trace4": 4, "fused4": 4}
    work = {"separate": 0, "trace8": 9, "trace4": 6, "fused4": 3}
    order = ["trace4", "fused4"] if raw["mode"].startswith("fusion") else ["separate", "trace8", "trace4"]
    shape = {"small": (1024, 6, 1), "diagnostic": (16384, 32, 3),
             "fusion-small": (1024, 6, 1), "fusion": (16384, 32, 4)}
    require(shape.get(raw["mode"]) == (n, lanes, len(raw["draws"])), "incomplete packed measurement")
    receipt = []
    for i, block in enumerate(raw["draws"]):
        for section in ("warmup", "packet"):
            packet = block[section]
            require(len(packet["common_request"]) == 9 and len(packet["immutable_common_dots"]) == 3
                    and [arm["arm"] for arm in packet["arms"]] == order[i%len(order):] + order[:i%len(order)], "packed pairing and order")
            for a in packet["arms"]:
                algorithm, w = a["arm"], a["worst_phase_sample"]
                job = w["logical_job"]
                g, c = divmod(job, len(labels))
                count, offset = (3, 7) if algorithm == "separate" else (1, g)
                require(w["expected_f40"] == fixture_job(fixture, job, section) and w["coefficient_index"] == 16*labels[c]+offset
                        and a["output_polynomial_pairs"] == count and a["torus_pair_coefficient_bytes"] == count*2*n*8
                        and a["checked_jobs"] == 8*lanes and a["automorphisms"] == work[algorithm], "packed result geometry")
                err = witness(p, w, mult[algorithm], n)
                require(a["modular_coefficient_misses"] == a["phase_budget_violations"] == (8*lanes if algorithm in failing else 0)
                        and ((err > BUDGET) == (algorithm in failing)), "packed phase gate")
        receipt.append({a["arm"]: a["conversion_process_cpu_ns"] for a in block["packet"]["arms"]}
                       | {"common_dot": block["packet"]["common_dot_process_cpu_ns"]})
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fresh-fusion", type=Path, help="validate a newly produced full fused comparison")
    args = parser.parse_args()
    fixture = json.loads(F20.read_bytes())
    if args.fresh_fusion:
        rows = packed(args.fresh_fusion.resolve(), fixture, None, required_mode="fusion")
        print(json.dumps(rows, indent=2, allow_nan=False))
        return
    aligned("batch-159-aligned-phase-small-raw.json", fixture, "small")
    forward = aligned("batch-159-aligned-phase-full-raw.json", fixture, "diagnostic")
    for size in ("small", "full"):
        packed(f"batch-162-preshift-rejected-{size}.json", fixture, OLD_PACKING, ("trace8", "trace4"))
        packed(f"batch-163-uncentered-fusion-rejected-{size}.json", fixture, PRE_FUSION_FIX, ("fused4",))
    packed("batch-162-packed-small-raw.json", fixture, PRE_FUSION_FIX)
    independent = packed("batch-162-packed-full-raw.json", fixture, PRE_FUSION_FIX)
    packed("batch-163-fused-small-raw.json", fixture, None)
    fused = packed("batch-163-fused-full-raw.json", fixture, None)
    receipt = {"schema": "mollu/batches-158-163/aligned-gain-replay/v1", "timing": "diagnostic", "aligned": forward,
               "scalar": bridge(fixture), "separate_packing_observations_ns": independent, "fused_observations_ns": fused,
               "paired_fused_over_trace4": median(x["fused4"]/x["trace4"] for x in fused),
               "paired_total_fused_over_trace4": median((x["fused4"]+x["common_dot"])/(x["trace4"]+x["common_dot"]) for x in fused)}
    print(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
