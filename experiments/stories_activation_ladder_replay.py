"""Validate Batch 087's paired activation-scale qualification receipts."""

import argparse
import json
import math
from pathlib import Path
from statistics import median

from experiments.stories_ffn_inherited_replay import LADDER_LAYER_SOURCES, read_receipt, source_digest
from experiments.stories_ffn_single_query_replay import P, ROOT, digest, require
from experiments.stories_first_layer_basis_replay import (
    CHECKPOINTS, DEGREE, REQUEST_BYTES, RESPONSE_BYTES, check_checkpoint, expected_caps,
    finite_nonnegative, inventory,
)
from experiments.stories_first_layer_replay import ADJUSTED_Q, FIXTURE, QUALIFICATION


ARMS = ("control", "boosted")
BOOSTS = dict(zip(ARMS, (1, 4), strict=True))
BOOSTED_Q = (*ADJUSTED_Q[:1], 68718428161, 68720459777, 68720066561, 68722032641, 68725309441, *ADJUSTED_Q[6:])
BASES = dict(zip(ARMS, (ADJUSTED_Q, BOOSTED_Q), strict=True))
COMMAND = [".check/b087/quantized.test", "-test.v", "-test.run", "^TestBatch087ActivationLadder$"]


def scale_geometry():
    fit = json.loads((ROOT / "benchmarks/batch-074-first-layer-refit.json").read_bytes())
    require(fit["composition_fixture_sha256"] == FIXTURE, "hidden-scale coefficient does not bind the fixture")
    coefficient = abs(128*fit["refit"]["chebyshev"][8]/9)
    geometry = {}
    for arm, qs in BASES.items():
        gate = 34 + math.log2(BOOSTS[arm])
        hidden = 9*gate - math.log2(coefficient) - sum(k*math.log2(qs[l]) for l, k in ((5, 4), (4, 2), (3, 1), (2, 1)))
        geometry[arm] = dict(gate_log_scale=gate, hidden_log_scale=hidden,
                             down_plaintext_log_scale=34 + math.log2(qs[1]) - hidden,
                             exposed_qp_log2=math.log2(math.prod((*qs, *P))))
    return geometry


def validate_plans(run, caps):
    require(run["schema"] == "mollu/batch-087/activation-ladder/v1"
            and set(run["plans"]) == set(ARMS) and all(type(q) is int for q in (*run["q"], *run["p"])),
            "wrong activation-ladder receipt")
    stages = {"attention": 13, "projection": 6, "down": 1}
    prepared = 64*DEGREE*8*sum(level+2 for level in stages.values())
    for arm, plan in run["plans"].items():
        require(tuple(plan["q"]) == BASES[arm] and tuple(plan["p"]) == P
                and all(type(q) is int for q in (*plan["q"], *plan["p"]))
                and plan["boost"] == BOOSTS[arm], "unexpected activation basis or boost")
        require(plan["galois_key_levels"] == {str(k): l for k, l in caps.items()}
                and plan["relinearization_level"] == 19, "wrong native consumer cap union")
        for stage, level in stages.items():
            require((plan[f"{stage}_level"], plan[f"{stage}_diagonals"]) == (level, 64), "wrong matched linear transform")
        require(plan["prepared_coefficient_bytes"] == prepared and plan["preparation_ns"] > 0, "wrong prepared coefficient bytes")
    return prepared


def sample_gate(row, scales):
    require((row["request_bytes"], row["response_bytes"]) == (REQUEST_BYTES, RESPONSE_BYTES),
            "packet size changed")
    require(abs(row["hidden_log_scale"]-scales["hidden_log_scale"]) < 1e-9, "wrong antiderivative output scale")
    failed_stages = []
    for check, contract in zip(row["checkpoints"], CHECKPOINTS, strict=True):
        stage, level, scale = contract
        if stage == "gate":
            scale = scales["gate_log_scale"]
        require(finite_nonnegative(check["max_absolute_error"]), "nonfinite checkpoint error")
        if not check_checkpoint(check, (stage, level, scale)):
            failed_stages.append(stage)
    m = row["weighted_antiderivative_error"]
    require(m["name"] == "antiderivative_backend"
            and finite_nonnegative(m["maximum"]) and finite_nonnegative(m["rms"])
            and m["rms"] <= m["maximum"] + 1e-15, "invalid weighted error metric")
    sq, energy, relative = (row[k] for k in ("original_squared_error", "original_energy", "original_relative"))
    require(all(map(finite_nonnegative, (sq, energy, relative))) and energy > 0
            and math.isclose(relative, math.sqrt(sq)/max(math.sqrt(energy), 2**-20), rel_tol=1e-12),
            "invalid original-model error metric")
    if relative > .15:
        failed_stages.append("original_relative")
    require(row["pass"] is (not failed_stages), "sample gate does not match the recorded errors")
    return m["rms"], failed_stages


def replay(qualification, process, *, failed=False, check_source=False, binary=None):
    run, qid, _, _ = read_receipt(qualification, process, "qualification", "087", fixture=FIXTURE, degree=DEGREE,
                                  primes=ADJUSTED_Q, completed=not failed)
    require(json.loads(process.read_bytes())["command"] == COMMAND, "unexpected qualification executable")
    if check_source:
        require(run["source_sha256"] == source_digest(LADDER_LAYER_SOURCES), "qualification source changed")
    if binary is not None:
        require(run["binary_sha256"] == digest(binary.read_bytes()), "qualification executable changed")
    scales = scale_geometry()
    caps = expected_caps()
    prepared = validate_plans(run, caps)
    keys, coefficient_bytes, key_bytes = inventory(caps, 1)
    require(len(run["blocks"]) == 2, "expected two independent key draws")
    rows = {a: [] for a in ARMS}
    fingerprints, violations, draws = set(), [], []
    for draw, block in enumerate(run["blocks"]):
        order = ARMS if draw == 0 else ARMS[::-1]
        require(block["draw"] == draw and tuple(block["order"]) == order, "incorrect paired execution order")
        require(block["inventory"] == dict.fromkeys(ARMS, keys) and block["key_bytes"] == dict.fromkeys(ARMS, key_bytes),
                "realized cap inventory changed")
        require(len(block["samples"]) == 2*len(QUALIFICATION), "missing qualification pairs")
        ratios = []
        for i, token in enumerate(QUALIFICATION):
            rms = {}
            for arm, row in zip(order, block["samples"][2*i:2*i+2], strict=True):
                require(row["arm"] == arm and row["token"] == token, "wrong paired token")
                h = row["input_sha256"]
                require(len(h) == 64 and len(bytes.fromhex(h)) == 32 and h not in fingerprints,
                        "missing distinct encrypted packet identity")
                fingerprints.add(h)
                rms[arm], reasons = sample_gate(row, scales[arm])
                rows[arm].append(row)
                if reasons:
                    violations.append(dict(draw=draw, arm=arm, token=token, gates=reasons))
            require(rms["control"] > 0 and math.isfinite(rms["boosted"]/rms["control"]), "undefined paired RMS ratio")
            ratios.append(rms["boosted"]/rms["control"])
        paired = median(ratios)
        require(math.isclose(block["median_paired_rms_ratio"], paired, rel_tol=1e-14), "paired median differs")
        draws.append(dict(draw=draw, order=list(order), paired_rms_ratios=ratios, median_paired_rms_ratio=paired))
    summary = {}
    for arm, samples in rows.items():
        aggregate = math.sqrt(math.fsum(s["original_squared_error"] for s in samples)
                              / math.fsum(s["original_energy"] for s in samples))
        summary[arm] = dict(**{k: round(v, 9) for k, v in scales[arm].items()}, samples=len(samples),
                            sampled_passes=sum(s["pass"] for s in samples),
                            aggregate_original_relative=aggregate,
                            worst_original_relative=max(s["original_relative"] for s in samples),
                            stage_maxima={stage: max(s["checkpoints"][i]["max_absolute_error"] for s in samples)
                                          for i, (stage, _, _) in enumerate(CHECKPOINTS)},
                            weighted_antiderivative_rms_max=max(s["weighted_antiderivative_error"]["rms"] for s in samples))
    candidate = summary["boosted"]
    accepted = (candidate["sampled_passes"] == 2*len(QUALIFICATION) and candidate["aggregate_original_relative"] <= .05
                and all(d["median_paired_rms_ratio"] <= .5 for d in draws))
    require(accepted is (not failed), "qualification completion differs from the frozen decision")
    return dict(schema="mollu/batch-087/activation-ladder-replay/v1", qualification_sha256=qid,
                qualification_passed=accepted, ciphertexts=len(fingerprints), draw_results=draws,
                arms=summary, sample_gate_violations=violations, timing_eligible=False,
                added_qp_log2=round(scales["boosted"]["exposed_qp_log2"]-scales["control"]["exposed_qp_log2"], 9),
                key_coefficient_bytes_per_arm=coefficient_bytes, key_serialized_bytes_per_arm=key_bytes,
                prepared_coefficient_bytes_per_arm=prepared, request_bytes=REQUEST_BYTES, response_bytes=RESPONSE_BYTES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stem = ROOT / "benchmarks/batch-087-activation-ladder"
    parser.add_argument("--qualification", type=Path, default=Path(f"{stem}-qualification.json"))
    parser.add_argument("--process", type=Path, default=Path(f"{stem}-qual-process.json"))
    parser.add_argument("--check-current-sources", action="store_true")
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--failure", action="store_true")
    args = parser.parse_args()
    output = replay(args.qualification, args.process, check_source=args.check_current_sources,
                    binary=args.binary, failed=args.failure)
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
