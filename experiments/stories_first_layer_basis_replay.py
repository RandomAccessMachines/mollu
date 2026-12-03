"""Replay the paired one- and two-prime whole-layer receipts for Batch 082."""

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median

from experiments.stories_ffn_inherited_replay import (
    BASIS_LAYER_SOURCES,
    read_receipt,
    source_digest,
)
from experiments.stories_ffn_single_query_replay import P, ROOT, digest, require
from experiments.stories_first_layer_replay import ADJUSTED_Q, FIXTURE, QUALIFICATION, TIMED, WARMUP, sample_stats


ARMS = ("one_p", "two_p")
BASES = {ARMS[0]: P, ARMS[1]: (*P, 4503599626321921)}
DEGREE = 32768
GATE = 5e-4
REQUEST_BYTES, RESPONSE_BYTES = 10486382, 524606
RMS_ROTATIONS = (1, 2, 4, 8, 16, 32)
BSGS_ROTATIONS = (*range(1, 8), *range(8, 64, 8))
CHECKPOINTS = (
    ("attention_energy_coordinate", 18, math.log2(2**68 * 64 * (13/200) / ADJUSTED_Q[19])),
    ("attention_normalized", 13, 40),
    ("attention_residual", 12, 34),
    ("ffn_energy_coordinate", 11, math.log2(2**68 * 64 * (2/25) / ADJUSTED_Q[12])),
    ("ffn_normalized", 6, 40),
    ("gate", 5, 34),
    ("ffn", 0, 34),
    ("ffn_residual", 0, 34),
)


def expected_caps():
    # All three dense maps have offsets 0..63. Their width-eight BSGS
    # rotations are covered by the attention transform at Q level 13.
    cap = {pow(5, shift, 2*DEGREE): 13 for shift in BSGS_ROTATIONS}
    cap.update({pow(5, shift, 2*DEGREE): 18 for shift in RMS_ROTATIONS})
    cap[2*DEGREE-1] = 1  # Real extraction by conjugation.
    cap.update({pow(5, shift, 2*DEGREE): 0 for shift in (64, 128)})
    return cap


def inventory(caps, p_count, relin_level=19):
    rows = []
    coefficient_bytes = 0
    for element, level in [(0, relin_level), *sorted(caps.items())]:
        digits = (level + p_count) // p_count
        limbs = level + 1 + p_count
        coefficient_bytes += digits * limbs * DEGREE * 16
        # A native gadget has its header, then one two-polynomial
        # record per digit. Each polynomial limb includes its length.
        gadget_bytes = 16 + digits * (48 + 16 * limbs * (DEGREE + 1))
        row = dict(q_level=level, p_level=p_count-1, rns_digits=digits,
                   serialized_bytes=gadget_bytes + (16 if element else 0))
        if element:
            row["galois_element"] = element
        rows.append(row)
    bank_bytes = 6 + sum(row["serialized_bytes"] for row in rows) + 8*len(caps)
    return rows, coefficient_bytes, bank_bytes


def validate_plans(run):
    require(run["schema"] == "mollu/batch-082/first-layer-basis/v1"
            and run["profile"] == "082"
            and run["maximum_error_gate"] == GATE and run["output_slots"] == 256
            and all(type(q) is int for q in (*run["q"], *run["p"])), "B082 contract changed")
    require(run["secret_distribution"] == {"Type": "Ternary", "P": 2/3}
            and run["error_distribution"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}, "sampler changed")
    require(set(run["plans"]) == set(ARMS), "missing deployment plan")
    caps = expected_caps()
    result = {}
    for arm in ARMS:
        plan, basis = run["plans"][arm], BASES[arm]
        p_count = len(basis)
        require(tuple(plan["p"]) == basis and all(type(p) is int for p in plan["p"]), "wrong special basis")
        require(plan["galois_key_levels"] == {str(k): l for k, l in caps.items()}
                and plan["relinearization_level"] == 19, "wrong consumer cap union")
        stages = {"attention": 13, "projection": 6, "down": 1}
        for stage, level in stages.items():
            require(plan[f"{stage}_diagonals"] == 64 and plan[f"{stage}_level"] == level,
                    "matched level or 64-diagonal map changed")
        prepared = sum(64*DEGREE*8*(l+1+p_count) for l in stages.values())
        require(plan["prepared_coefficient_bytes"] == prepared and plan["preparation_ns"] > 0,
                "wrong prepared operand footprint")
        rows, coefficient, serialized = inventory(caps, p_count)
        result[arm] = dict(p=list(basis), inventory=rows, coefficient_bytes=coefficient,
                           serialized_key_bytes=serialized, prepared_coefficient_bytes=prepared,
                           rns_rows=sum(k["rns_digits"] for k in rows),
                           max_exposed_log2_qp=round(math.log2(math.prod((*ADJUSTED_Q, *basis))), 9))
    return result


def finite_nonnegative(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def check_checkpoint(row, contract):
    stage, level, scale = contract
    require((row["stage"], row["level"], row["physical_slots"]) == (stage, level, DEGREE//2)
            and abs(row["log_scale"]-scale) < 1e-9, "checkpoint representation changed")
    error = row["max_absolute_error"]
    passed = finite_nonnegative(error) and error <= GATE
    require(error is None or finite_nonnegative(error), "invalid checkpoint metric")
    require(row["pass"] is passed and -1 <= row["worst_slot"] < DEGREE//2,
            "checkpoint evidence contradicts recorded gate")
    return passed


def release_failures(s, first_failed_checkpoint):
    reason = s.get("failure", "")
    peak, relative = s["output_max_error"], s["original_relative"]
    squared, energy = s["squared_residual"], s["expected_energy"]
    if first_failed_checkpoint or reason == "nonfinite_response":
        require(reason == (first_failed_checkpoint or "nonfinite_response")
                and peak is relative is squared is energy is None, "failure reason or missing release metrics differ")
        return [] if first_failed_checkpoint else [[reason, None]]
    require(finite_nonnegative(peak), "invalid release error")
    if reason == "nonfinite_model_comparison":
        require(relative is squared is energy is None, "missing model metrics contradict recorded failure")
        return [[reason, None]]
    require(finite_nonnegative(energy) and energy > 0
            and finite_nonnegative(squared) and finite_nonnegative(relative)
            and math.isclose(relative, math.sqrt(squared)/max(math.sqrt(energy), 2**-20), rel_tol=1e-12),
            "wrong original-model relative error")
    breaches = [[k, v] for k, v, threshold in (
        ("output_max_error", peak, GATE), ("original_relative", relative, .15)) if v > threshold]
    require(reason == ("response_accuracy" if breaches else ""), "recorded release status differs from observed gate")
    return breaches


def inspect_rows(rows, order, tokens, shapes, *, qualification, separate_inputs=False):
    require(len(rows) == 2*len(tokens), "missing paired observations")
    ids, failures = [], []
    for i, token in enumerate(tokens):
        pair = rows[2*i:2*i+2]
        fingerprints = {s["input_sha256"] for s in pair}
        require(len(fingerprints) == (2 if separate_inputs else 1)
                and all(len(h) == 64 and len(bytes.fromhex(h)) == 32 for h in fingerprints),
                "incorrect pairing of encrypted inputs")
        ids.extend(sorted(fingerprints))
        for arm, s in zip(order, pair, strict=True):
            require(s["arm"] == arm and s["token"] == token, "wrong paired row order")
            require(s["evaluation_key_bytes"] == shapes[arm]["serialized_key_bytes"]
                    and (s["request_bytes"], s["response_bytes"]) == (shapes[arm].get("request_bytes", REQUEST_BYTES), RESPONSE_BYTES),
                    "wrong deployed key or wire size")
            require((s["output_level"], s["output_degree"], s["output_slots"], s["output_log_scale"]) == (0, 1, 256, 34),
                    "wrong ordinary output metadata")
            span = [s[k] for k in ("predecessor_ns", "ffn_ns", "residual_ns")]
            require(min(span) > 0 and sum(span) == s["online_ns"] and s["through_release_ns"] > s["online_ns"]
                    and all(type(s[k]) is int and s[k] >= 0 for k in ("allocated_bytes", "allocations", "gc_cycles")),
                    "wrong timing span or allocation record")
            checkpoints = s.get("checkpoints", [])
            contracts = shapes[arm].get("checkpoints", CHECKPOINTS) if qualification else ()
            require(len(checkpoints) == len(contracts), "missing or unexpected checkpoint inspection")
            first_failed_checkpoint = None
            for observed, contract in zip(checkpoints, contracts, strict=True):
                if not check_checkpoint(observed, contract):
                    first_failed_checkpoint = first_failed_checkpoint or contract[0]
                    failures.append([arm, token, contract[0], observed["max_absolute_error"]])
            failures.extend([arm, token, *item] for item in release_failures(s, first_failed_checkpoint))
    return ids, failures


def combine_rows(run, shapes, *, qualification, arms=ARMS, separate_inputs=False):
    blocks = (QUALIFICATION,)*2 if qualification else TIMED
    require(len(run["blocks"]) == len(blocks), "wrong key draw count")
    rows = {arm: [] for arm in arms}
    fingerprints, failures = set(), []
    for draw, (block, tokens) in enumerate(zip(run["blocks"], blocks, strict=True)):
        order = arms if draw % 2 == 0 else arms[::-1]
        require(block["draw"] == draw and tuple(block["order"]) == order, "wrong draw identity or arm order")
        require(block["key_inventory"] == {a: shapes[a]["inventory"] for a in arms}
                and block["key_bytes"] == {a: shapes[a]["serialized_key_bytes"] for a in arms}
                and set(block["keygen_ns"]) == set(arms) and all(x > 0 for x in block["keygen_ns"].values()),
                "realized key inventory does not match consumer closure")
        groups = [("samples", tokens)]
        if not qualification:
            groups.insert(0, ("warmup", (WARMUP[draw],)))
        else:
            require(not block.get("warmup"), "qualification has an unexpected warmup")
        for field, roster in groups:
            ids, breaches = inspect_rows(block[field], order, roster, shapes,
                                         qualification=qualification, separate_inputs=separate_inputs)
            require(len(set(ids)) == len(ids) and fingerprints.isdisjoint(ids), "an encrypted input was reused across pairs")
            fingerprints.update(ids)
            failures.extend([draw, *item] for item in breaches)
        for s in block["samples"]:
            rows[s["arm"]].append(s)
    for arm, samples in rows.items():
        if all(finite_nonnegative(s["squared_residual"]) for s in samples):
            ratio = math.sqrt(math.fsum(s["squared_residual"] for s in samples)
                              / math.fsum(s["expected_energy"] for s in samples))
            if ratio > .05:
                failures.append([None, arm, None, "aggregate_original_relative", ratio])
    return rows, fingerprints, failures


def compare(rows, field):
    pairs = list(zip(*(rows[a] for a in ARMS), strict=True))
    ratios = [Fraction(b[field], a[field]) for a, b in pairs]
    by_draw = [median(ratios[i:i+2]) for i in range(0, len(ratios), 2)]
    favorable = sum(r < 1 for r in by_draw)
    return dict(median_ratio=float(median(ratios)), min_ratio=float(min(ratios)), max_ratio=float(max(ratios)),
                median_difference_ns=median(b[field]-a[field] for a, b in pairs),
                paired_ratios=list(map(float, ratios)), paired_differences_ns=[b[field]-a[field] for a, b in pairs],
                draw_median_ratios=list(map(float, by_draw)), favorable_draws=favorable,
                candidate_first_ratio=float(median(ratios[2::4]+ratios[3::4])),
                candidate_second_ratio=float(median(ratios[0::4]+ratios[1::4])),
                wins=sum(r < 1 for r in ratios), time_gate=median(ratios) <= Fraction(19, 20) and favorable >= 3)


def qualification_summary(rows, checkpoints=CHECKPOINTS):
    maxima = {}
    for index, (stage, _, _) in enumerate(checkpoints):
        values = [s["checkpoints"][index]["max_absolute_error"] for s in rows]
        maxima[stage] = max((v for v in values if v is not None), default=None)
    available = [s for s in rows if s["original_relative"] is not None]
    summary = dict(samples=len(rows), sampled_passes=sum(not s.get("failure") for s in rows),
                   checkpoint_maxima=maxima, release_metrics_samples=len(available))
    if available:
        stats = sample_stats(available)
        summary["available_release_metrics"] = {k: stats[k] for k in (
            "aggregate_original_relative", "max_original_relative", "max_backend_error")}
    return summary


def bound_run(path, process, mode, *, completed=True):
    run, run_hash, others, observations = read_receipt(
        path, process, mode, "082", fixture=FIXTURE, degree=DEGREE, primes=ADJUSTED_Q, completed=completed)
    observed = json.loads(process.read_bytes())
    require(observed["command"] == [".check/b082/quantized.test", "-test.v", "-test.run", "^TestBatch082FirstLayerBasis$"],
            "observer command differs from the frozen executable")
    require(type(run["pid"]) is int and run["pid"] > 0
            and type(run["process_peak_rss_bytes"]) is int and run["process_peak_rss_bytes"] > 0,
            "missing process identity or combined peak RSS")
    for field in ("binary_sha256", "source_sha256"):
        require(len(run[field]) == 64 and len(bytes.fromhex(run[field])) == 32, "invalid source or executable digest")
    return run, run_hash, others, observations


def replay(qualification, qual_process, timing=None, process=None, *, failed=False, check_source=False, binary=None):
    q, qid, _, _ = bound_run(qualification, qual_process, "qualification", completed=not failed)
    require(q["qualification_sha256"] == "", "qualification unexpectedly depends on another run")
    if check_source:
        require(q["source_sha256"] == source_digest(BASIS_LAYER_SOURCES), "qualification source does not match")
    if binary is not None:
        require(q["binary_sha256"] == digest(binary.read_bytes()), "qualification executable does not match")
    shapes = validate_plans(q)
    qualified, ids, breaches = combine_rows(q, shapes, qualification=True)
    require(bool(breaches) == failed, "qualification completion differs from replayed gates")
    out = dict(schema="mollu/batch-082/first-layer-basis-replay/v1", qualification_sha256=qid,
               qualification_passed=not failed, qualification_violations=breaches, key_geometry=shapes,
               qualification_draws=len(q["blocks"]), qualification_ciphertext_pairs=len(ids),
               request_bytes=REQUEST_BYTES, response_bytes=RESPONSE_BYTES,
               qualification={a: qualification_summary(rows) for a, rows in qualified.items()},
               timing_eligible=False)
    keys = Fraction(shapes[ARMS[1]]["serialized_key_bytes"], shapes[ARMS[0]]["serialized_key_bytes"])
    out.update(key_ratio=float(keys), wire_ratio=1.0, storage_gate=keys <= Fraction(19, 20))
    if timing is None:
        require(process is None, "missing timing receipt")
        return out
    require(not failed and process is not None, "timing requires a complete qualification and process receipt")
    t, tid, others, observations = bound_run(timing, process, "timing")
    require(t["qualification_sha256"] == qid and t["execution_id"] != q["execution_id"]
            and all(t[k] == q[k] for k in ("source_sha256", "source_revision", "binary_sha256", "platform", "go_version")),
            "timed execution did not use its qualified executable")
    require(validate_plans(t) == shapes, "timed deployment plan differs from qualification")
    timed, tids, timed_breaches = combine_rows(t, shapes, qualification=False)
    require(ids.isdisjoint(tids) and not timed_breaches, "timing input reused or output failed acceptance")
    fields = ("online_ns", "through_release_ns", "predecessor_ns", "ffn_ns", "residual_ns")
    paired = {field: compare(timed, field) for field in fields}
    out.update(diagnostic_timing=True, timing_eligible=False, timing_sha256=tid, other_processes=others,
               process_observations=observations, combined_process_peak_rss_bytes=t["process_peak_rss_bytes"],
               timing_draws=len(t["blocks"]), timing_ciphertext_pairs=sum(len(tokens) for tokens in TIMED),
               timed={a: sample_stats(rows) for a, rows in timed.items()}, paired=paired,
               joint_diagnostic_gate=out["storage_gate"] and paired["online_ns"]["time_gate"])
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stem = ROOT / "benchmarks/batch-082-first-layer"
    parser.add_argument("--qualification", type=Path, default=Path(f"{stem}-qualification.json"))
    parser.add_argument("--qual-process", type=Path, default=Path(f"{stem}-qual-process.json"))
    parser.add_argument("--timing", type=Path)
    parser.add_argument("--process", type=Path)
    parser.add_argument("--failure", action="store_true")
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--check-current-sources", action="store_true")
    a = parser.parse_args()
    result = replay(a.qualification, a.qual_process, a.timing, a.process,
                    failed=a.failure, check_source=a.check_current_sources, binary=a.binary)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
