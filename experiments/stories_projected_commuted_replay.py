"""Validate the real-projection qualification and optional diagnostic CPU receipts."""

import argparse
from datetime import datetime
from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median

from experiments.stories_ffn_inherited_replay import PROJECTED_LAYER_SOURCES, read_receipt, source_digest
from experiments.stories_ffn_single_query_replay import P, ROOT, digest, require
from experiments.stories_first_layer_basis_replay import DEGREE, RESPONSE_BYTES, finite_nonnegative, inventory
from experiments.stories_first_layer_replay import FIXTURE, QUALIFICATION
from experiments.stories_restored_commuted_replay import (
    ARMS, BASES, BOOSTED_Q, COMMUTED_CHECKPOINTS, COMMUTED_Q, REQUEST_BYTES,
    RMS_ROTATIONS, SEQUENTIAL_CHECKPOINTS, expected_caps, inspect_row,
)
from experiments.stories_restored_cpu_replay import TIMED, TIMING, WARMUPS, endpoints, inspect_pair


SCHEMA = "mollu/batch-092/projected-commuted-layer/v1"
COMMAND = [".check/b092/quantized.test", "-test.v", "-test.run", "^TestBatch092ProjectedCommuted$"]
PROJECTIONS = ("ffn_affine_input", "ffn_inverse_root")
PROJECTED_CHECKPOINTS = (
    *COMMUTED_CHECKPOINTS[:6],
    ("ffn_inverse_root", 6, math.log2(2*COMMUTED_Q[6])),
    ("ffn_affine", 6, 35),
    *COMMUTED_CHECKPOINTS[8:],
)


def check_plans(run):
    require(run["schema"] == SCHEMA and set(run["plans"]) == set(ARMS)
            and all(type(q) is int for q in (*run["q"], *run["p"])), "wrong projected-layer receipt")
    shapes = {}
    for arm, checkpoints, levels in zip(ARMS, (SEQUENTIAL_CHECKPOINTS, PROJECTED_CHECKPOINTS),
                                       ((13, 6, 1), (13, 7, 1)), strict=True):
        q, plan = BASES[arm], run["plans"][arm]
        caps, relin = expected_caps(), len(q)-1
        if arm == "commuted":
            caps.update({pow(5, k, 2*DEGREE): 16 for k in RMS_ROTATIONS})
            caps[2*DEGREE-1] = 7
        require(tuple(plan["q"]) == q and tuple(plan["p"]) == P and plan["boost"] == 4
                and all(type(x) is int for x in (*plan["q"], *plan["p"]))
                and plan["galois_key_levels"] == {str(k): v for k, v in caps.items()}
                and plan["relinearization_level"] == relin, "wrong RLWE basis or projected cap union")
        for name, level in zip(("attention", "projection", "down"), levels, strict=True):
            require((plan[f"{name}_level"], plan[f"{name}_diagonals"]) == (level, 64), "wrong fixed linear transform")
        prepared = 64*DEGREE*8*sum(level+2 for level in levels)
        require(plan["prepared_coefficient_bytes"] == prepared and plan["preparation_ns"] > 0, "wrong prepared footprint")
        keys, coefficients, serialized = inventory(caps, 1, relin)
        qp = math.prod((*q, *P))
        require(plan["qp_product_decimal"] == str(qp), "wrong reported QP product")
        size = REQUEST_BYTES - 2*(DEGREE+1)*8*(len(BOOSTED_Q)-len(q))
        shapes[arm] = dict(inventory=keys, checkpoints=checkpoints, serialized_key_bytes=serialized,
                           coefficient_key_bytes=coefficients, prepared_coefficient_bytes=prepared,
                           rns_rows=sum(k["rns_digits"] for k in keys), request_bytes=size,
                           roundtrip_bytes=size+RESPONSE_BYTES, exact_qp_product=str(qp),
                           exposed_qp_log2=round(math.log2(qp), 9))
    return shapes


def draw_order(block, draw, shapes):
    order = ARMS if draw % 2 == 0 else ARMS[::-1]
    require(block["draw"] == draw and tuple(block["order"]) == order, "wrong draw or start order")
    require(block["inventory"] == {a: shapes[a]["inventory"] for a in ARMS}
            and block["key_bytes"] == {a: shapes[a]["serialized_key_bytes"] for a in ARMS}
            and set(block["issue_ns"]) == set(ARMS) and all(n > 0 for n in block["issue_ns"].values()),
            "wrong realized key closure or issuance record")
    return order


def model_aggregate(samples):
    return math.sqrt(math.fsum(s["original_squared_error"] for s in samples)
                     / math.fsum(s["original_energy"] for s in samples))


def bound_run(path, process, mode, *, failed=False, check_source=False, binary=None):
    run, run_hash, others, observations = read_receipt(path, process, mode, "092", fixture=FIXTURE, degree=DEGREE,
                                                     primes=BOOSTED_Q, special=P, completed=not failed)
    require(json.loads(process.read_bytes())["command"] == COMMAND, "unexpected projected-layer executable")
    peak = run["process_peak_rss_bytes"]
    require(type(peak) is int and peak > 0, "missing whole-process peak RSS")
    if check_source:
        require(run["source_sha256"] == source_digest(PROJECTED_LAYER_SOURCES), "projected-layer source changed")
    if binary is not None:
        require(run["binary_sha256"] == digest(binary.read_bytes()), "projected-layer executable changed")
    return run, run_hash, others, observations


def qualify(run, run_hash, shapes, *, failed):
    require(run["qualification_sha256"] == "" and len(run["blocks"]) == 2, "wrong qualification block count or parent")
    seen, failures, witnesses, rows = set(), [], [], {a: [] for a in ARMS}
    for draw, block in enumerate(run["blocks"]):
        order = draw_order(block, draw, shapes)
        require(len(block["samples"]) == 2*len(QUALIFICATION) and not block.get("warmup") and not block.get("timed"),
                "missing qualification pairs or unexpected timings")
        projected_128 = None
        for i, token in enumerate(QUALIFICATION):
            pair = block["samples"][2*i:2*i+2]
            require(pair[0]["original_energy"] == pair[1]["original_energy"], "model denominator differs within pair")
            for arm, row in zip(order, pair, strict=True):
                require((row["arm"], row["token"]) == (arm, token), "wrong qualification pair")
                key = bytes.fromhex(row["input_sha256"])
                require(len(row["input_sha256"]) == 64 and len(key) == 32 and key not in seen, "missing fresh qualification input")
                seen.add(key)
                misses = inspect_row(row, shapes[arm])
                if misses:
                    failures.append(dict(draw=draw, arm=arm, token=token, gates=misses))
                projected = row.get("imaginary_projection", {})
                require(set(projected) == (set(PROJECTIONS) if arm == "commuted" else set()), "wrong projection diagnostic scope")
                for values in projected.values():
                    require(set(values) == {"before", "after"} and all(map(finite_nonnegative, values.values())),
                            "nonfinite imaginary projection diagnostic")
                rows[arm].append(row)
                if token == 128 and arm == "commuted":
                    projected_128 = row
        witness = block["witness"]
        require((witness["arm"], witness["token"]) == ("commuted", 128)
                and witness["input_sha256"] == projected_128["input_sha256"]
                and witness["original_energy"] == projected_128["original_energy"]
                and not witness.get("imaginary_projection"), "witness must use the primary short token-128 ciphertext")
        misses = inspect_row(witness, {**shapes["commuted"], "checkpoints": COMMUTED_CHECKPOINTS})
        gates = ("gate", "ffn", "ffn_residual")
        peaks = lambda s: {c["stage"]: c["max_absolute_error"] for c in s["checkpoints"] if c["stage"] in gates}
        witnesses.append(dict(draw=draw, token=128, input_sha256=witness["input_sha256"],
                              unprojected_passed=witness["pass"], unprojected_failed_stages=misses,
                              unprojected_stage_errors=peaks(witness), projected_passed=projected_128["pass"],
                              projected_stage_errors=peaks(projected_128)))
    stats = {}
    for arm, samples in rows.items():
        aggregate = model_aggregate(samples)
        if aggregate > .05:
            failures.append(dict(arm=arm, aggregate_original_relative=aggregate))
        stats[arm] = dict(samples=len(samples), passes=sum(s["pass"] for s in samples),
                          aggregate_original_relative=aggregate,
                          worst_original_relative=max(s["original_relative"] for s in samples),
                          stage_maxima={name: max(s["checkpoints"][i]["max_absolute_error"] for s in samples)
                                        for i, (name, _, _) in enumerate(shapes[arm]["checkpoints"])})
    require(bool(failures) == failed, "qualification completion differs from primary gates")
    imag = {}
    for name in PROJECTIONS:
        pairs = [s["imaginary_projection"][name] for s in rows["commuted"]]
        imag[name] = dict(before_max=max(s["before"] for s in pairs), after_max=max(s["after"] for s in pairs),
                         decreased=sum(s["after"] < s["before"] for s in pairs), samples=len(pairs))
    joins = {stage: {metric: max(s["local_joins"][stage][metric] for s in rows["commuted"])
                     for metric in ("maximum", "rms")} for stage in ("attention", "ffn")}
    return dict(schema="mollu/batch-092/projected-commuted-replay/v1", qualification_sha256=run_hash,
                qualification_passed=not failed, qualification_violations=failures, qualification_draws=2,
                plaintext_pairs=len(seen)//2, encrypted_inputs=len(seen), qualification=stats, witness_pairs=witnesses,
                qualification_process_peak_rss_bytes=run["process_peak_rss_bytes"],
                imaginary_projection=imag, local_join_maxima=joins, timing_eligible=False), seen


def timing_replay(run, run_hash, shapes, seen, others, observations, *, failed):
    require(len(run["blocks"]) == len(TIMED), "wrong timing draw count")
    pairs, failures, rows = [], [], {a: [] for a in ARMS}
    for draw, (block, tokens, warmup) in enumerate(zip(run["blocks"], TIMED, WARMUPS, strict=True)):
        order = draw_order(block, draw, shapes)
        require(len(block["timed"]) == 2*len(tokens) and not block.get("samples") and not block.get("witness"),
                "wrong timed roster or unexpected qualification rows")
        failures.extend(dict(draw=draw, **f) for f in inspect_pair(block["warmup"], order, warmup, shapes, seen, timed=False))
        for i, token in enumerate(tokens):
            order = ARMS if (draw+i) % 2 == 0 else ARMS[::-1]
            pair = block["timed"][2*i:2*i+2]
            failures.extend(dict(draw=draw, **f) for f in inspect_pair(pair, order, token, shapes, seen, timed=True))
            require(pair[0]["original_energy"] == pair[1]["original_energy"], "model denominator differs in timed pair")
            measures = {}
            for s in pair:
                counters = {k: s.get(k, 0) for k in (*TIMING, "server_gc_count")}
                counters["server_cpu_ns"] = counters["server_user_ns"] + counters["server_system_ns"]
                rows[s["arm"]].append(dict(**s, server_cpu_ns=counters["server_cpu_ns"]))
                measures[s["arm"]] = counters
            pairs.append(dict(draw=draw, token=token, first=order[0], arms=measures,
                              cpu_ratio=measures["commuted"]["server_cpu_ns"]/measures["sequential"]["server_cpu_ns"],
                              wall_ratio=measures["commuted"]["server_wall_ns"]/measures["sequential"]["server_wall_ns"]))
    result = {}
    for arm, samples in rows.items():
        aggregate = model_aggregate(samples)
        if aggregate > .05:
            failures.append(dict(arm=arm, aggregate_original_relative=aggregate))
        result[arm] = dict(aggregate_original_relative=aggregate, worst_original_relative=max(s["original_relative"] for s in samples),
                           maximum_complex_error=max(s["maximum_complex_error"] for s in samples),
                           medians={k: median(s.get(k, 0) for s in samples) for k in (*TIMING, "server_cpu_ns", "server_gc_count")},
                           median_issue_ns=median(b["issue_ns"][arm] for b in run["blocks"]))
    require(bool(failures) == failed, "timing completion differs from its accuracy gates")
    cpu, cpu_ratio = endpoints(pairs, "server_cpu_ns")
    wall, wall_ratio = endpoints(pairs, "server_wall_ns")
    control, candidate = (shapes[a] for a in ARMS)
    keys = Fraction(candidate["serialized_key_bytes"], control["serialized_key_bytes"])
    wire = Fraction(candidate["roundtrip_bytes"], control["roundtrip_bytes"])
    cpu_target = cpu_ratio <= Fraction(19, 20) and cpu["favorable_draws"] >= 3
    wall_target = wall_ratio <= 1
    storage_target = max(keys, wire) <= 1 and min(keys, wire) <= Fraction(19, 20)
    return dict(timing_sha256=run_hash, sampled_accuracy_passed=not failed, accuracy_violations=failures,
                timing_key_draws=len(TIMED), timed_pairs=len(pairs), warmup_pairs=len(WARMUPS),
                timing_eligible=False, diagnostic=True, reservation=False, process_observations=observations,
                other_processes=others, combined_process_peak_rss_bytes=run["process_peak_rss_bytes"],
                timed=result, pairs=pairs, cpu=cpu, wall=wall, cpu_target=cpu_target, wall_target=wall_target,
                storage_target=storage_target, diagnostic_target_met=not failed and cpu_target and wall_target and storage_target)


def replay(qualification, qual_process, timing=None, timing_process=None, *, failed=False, check_source=False, binary=None):
    require((timing is None) == (timing_process is None), "timing and its process receipt must be supplied together")
    q, qhash, _, _ = bound_run(qualification, qual_process, "qualification", failed=failed and timing is None,
                               check_source=check_source, binary=binary)
    shapes = check_plans(q)
    result, seen = qualify(q, qhash, shapes, failed=failed and timing is None)
    result["deployments"] = {a: {k: v for k, v in s.items() if k not in ("inventory", "checkpoints")} for a, s in shapes.items()}
    control, candidate = (shapes[a] for a in ARMS)
    result.update(key_ratio=candidate["serialized_key_bytes"]/control["serialized_key_bytes"],
                  wire_ratio=candidate["roundtrip_bytes"]/control["roundtrip_bytes"])
    if timing is not None:
        t, thash, others, observations = bound_run(timing, timing_process, "timing", failed=failed)
        require(t["qualification_sha256"] == qhash and t["execution_id"] != q["execution_id"]
                and all(t[k] == q[k] for k in ("source_revision", "source_sha256", "binary_sha256", "platform", "go_version"))
                and datetime.fromisoformat(q["ended_utc"]) <= datetime.fromisoformat(t["started_utc"]),
                "timing does not bind its completed qualification")
        require(check_plans(t) == shapes, "timed plan differs from qualification")
        result.update(timing_replay(t, thash, shapes, seen, others, observations, failed=failed))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stem = ROOT / "benchmarks/batch-092-projected-commuted"
    parser.add_argument("--qualification", type=Path, default=Path(f"{stem}-qualification.json"))
    parser.add_argument("--qual-process", type=Path, default=Path(f"{stem}-qual-process.json"))
    parser.add_argument("--timing", type=Path)
    parser.add_argument("--timing-process", type=Path)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--failure", action="store_true")
    parser.add_argument("--check-current-sources", action="store_true")
    args = parser.parse_args()
    report = replay(args.qualification, args.qual_process, args.timing, args.timing_process, failed=args.failure,
                    check_source=args.check_current_sources, binary=args.binary)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
