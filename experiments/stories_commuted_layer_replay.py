"""Validate Batch 083's separate-input depth and precision comparison."""

import argparse
import json
import math
from pathlib import Path

from experiments.stories_ffn_inherited_replay import COMMUTED_LAYER_SOURCES, read_receipt, source_digest
from experiments.stories_ffn_single_query_replay import ROOT, require
from experiments.stories_first_layer_basis_replay import (
    CHECKPOINTS, DEGREE, GATE, REQUEST_BYTES, RESPONSE_BYTES, RMS_ROTATIONS,
    combine_rows, expected_caps, inventory, qualification_summary,
)
from experiments.stories_first_layer_replay import ADJUSTED_Q, FIXTURE, LAYER_Q


ARMS = ("sequential", "commuted")
P = (4503599627763713,)
SHORT_Q = (*LAYER_Q[:11], ADJUSTED_Q[12], *LAYER_Q[12:17], ADJUSTED_Q[19])
COMMUTED_CHECKPOINTS = (
    ("attention_energy_coordinate", 16, math.log2(2**68 * 64 * (13/200) / SHORT_Q[17])),
    ("attention_inverse_root", 12, math.log2(64*SHORT_Q[12])),
    ("attention_residual", 11, 34),
    ("ffn_energy_coordinate", 10, math.log2(2**68 * 64 * (2/25) / SHORT_Q[11])),
    ("ffn_inverse_root", 6, math.log2(64*SHORT_Q[6])),
    *CHECKPOINTS[5:],
)


def replay(path, observer, *, failed, check_source):
    run, receipt_hash, others, observations = read_receipt(
        path, observer, "qualification", "083", fixture=FIXTURE, degree=DEGREE,
        primes=ADJUSTED_Q, special=P, completed=not failed)
    require(run["schema"] == "mollu/batch-083/commuted-first-layer/v1" and run["profile"] == "083"
            and run["selected_basis"] == "one_p" and run["qualification_sha256"] == ""
            and run["maximum_error_gate"] == GATE and run["output_slots"] == 256
            and set(run["plans"]) == set(ARMS), "wrong untimed comparison")
    require(run["secret_distribution"] == {"Type": "Ternary", "P": 2/3}
            and run["error_distribution"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2},
            "sampler changed")
    require(json.loads(observer.read_bytes())["command"] == [
        ".check/b083/quantized.test", "-test.v", "-test.run", "^TestBatch083CommutedLayer$"],
        "observer command differs from the frozen binary")
    if check_source:
        require(run["source_sha256"] == source_digest(COMMUTED_LAYER_SOURCES), "changed Layer 083 source")
    shapes = {}
    for i, (arm, q, relin, levels, checkpoints) in enumerate(zip(
            ARMS, (ADJUSTED_Q, SHORT_Q), (19, 17), ((13, 6, 1), (13, 7, 1)),
            (CHECKPOINTS, COMMUTED_CHECKPOINTS), strict=True)):
        caps = expected_caps()
        if i == 1:
            caps.update({pow(5, shift, 2*DEGREE): 16 for shift in RMS_ROTATIONS})
        plan = run["plans"][arm]
        require(tuple(plan["q"]) == q and tuple(plan["p"]) == P
                and all(type(p) is int for p in (*plan["q"], *plan["p"]))
                and plan["galois_key_levels"] == {str(k): v for k, v in caps.items()}
                and plan["relinearization_level"] == relin, "key transport or prefix changed")
        for stage, level in zip(("attention", "projection", "down"), levels, strict=True):
            require(plan[f"{stage}_diagonals"] == 64 and plan[f"{stage}_level"] == level,
                    "the declared folded affine geometry changed")
        prepared = sum(64*DEGREE*8*(level+2) for level in levels)
        require(plan["prepared_coefficient_bytes"] == prepared and plan["preparation_ns"] > 0,
                "prepared limb geometry changed")
        keys, coefficients, serialized = inventory(caps, 1, relin)
        shapes[arm] = dict(inventory=keys, coefficient_bytes=coefficients, serialized_key_bytes=serialized,
                           prepared_coefficient_bytes=prepared, rns_rows=sum(k["rns_digits"] for k in keys),
                           request_bytes=REQUEST_BYTES-(2*(DEGREE+1)*8)*(len(ADJUSTED_Q)-len(q)),
                           checkpoints=checkpoints, max_exposed_log2_qp=round(math.log2(math.prod((*q, *P))), 9))
    rows, ids, breaches = combine_rows(run, shapes, qualification=True, arms=ARMS, separate_inputs=True)
    require(bool(breaches) == failed, "recorded status differs from the recomputed gates")
    accuracy = {a: qualification_summary(rows[a], shapes[a]["checkpoints"]) for a in ARMS}
    deployment = {a: {k: v for k, v in shapes[a].items() if k not in ("inventory", "checkpoints")} for a in ARMS}
    base, candidate = (deployment[a] for a in ARMS)
    return dict(schema="mollu/batch-083/commuted-first-layer-replay/v1", qualification_sha256=receipt_hash,
                qualification_passed=not failed, qualification_violations=breaches, key_draws=len(run["blocks"]),
                plaintext_pairs=len(ids)//2, encrypted_inputs=len(ids), response_bytes=RESPONSE_BYTES,
                qualification=accuracy, deployments=deployment, timing_eligible=False,
                serialized_key_ratio=candidate["serialized_key_bytes"]/base["serialized_key_bytes"],
                total_wire_ratio=(candidate["request_bytes"]+RESPONSE_BYTES)/(base["request_bytes"]+RESPONSE_BYTES),
                combined_process_peak_rss_bytes=run["process_peak_rss_bytes"],
                process_observations=observations, other_processes=others)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stem = ROOT / "benchmarks/batch-083-commuted-layer"
    parser.add_argument("--qualification", type=Path, default=Path(f"{stem}-qualification.json"))
    parser.add_argument("--process", type=Path, default=Path(f"{stem}-qual-process.json"))
    parser.add_argument("--failure", action="store_true")
    parser.add_argument("--check-current-sources", action="store_true")
    a = parser.parse_args()
    print(json.dumps(replay(a.qualification, a.process, failed=a.failure, check_source=a.check_current_sources),
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
