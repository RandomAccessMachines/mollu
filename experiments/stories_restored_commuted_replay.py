"""Replay the two restored-commutation whole-layer qualification draws."""

import argparse
import json
import math
from pathlib import Path

from experiments.stories_activation_ladder_replay import BOOSTED_Q, scale_geometry
from experiments.stories_ffn_inherited_replay import RESTORED_LAYER_SOURCES, read_receipt, source_digest
from experiments.stories_ffn_single_query_replay import P, ROOT, digest, require
from experiments.stories_first_layer_basis_replay import (
    CHECKPOINTS, DEGREE, REQUEST_BYTES, RESPONSE_BYTES, RMS_ROTATIONS, check_checkpoint,
    expected_caps, finite_nonnegative, inventory,
)
from experiments.stories_first_layer_replay import FIXTURE, QUALIFICATION


ARMS = ("sequential", "commuted")
COMMUTED_Q = (
    140737488486401, 68718428161, 68720459777, 68720066561, 68722032641, 68725309441,
    274927845377, 17176854529, 17183408129, 17183932417, 17175674881, 87961108481,
    1099876728833, 17173774337, 17186357249, 17186947073, 17172791297, 71468187649,
)
BASES = dict(zip(ARMS, (BOOSTED_Q, COMMUTED_Q), strict=True))
COMMAND = [".check/b088/quantized.test", "-test.v", "-test.run", "^TestBatch088RestoredCommutedLayer$"]
SCHEMA = "mollu/batch-088/restored-commuted-layer/v1"
SEQUENTIAL_CHECKPOINTS = (*CHECKPOINTS[:5], ("gate", 5, 36), *CHECKPOINTS[6:])
COMMUTED_CHECKPOINTS = (
    ("attention_energy_coordinate", 16, math.log2(2**68*64*(13/200)/COMMUTED_Q[17])),
    ("attention_inverse_root", 12, math.log2(COMMUTED_Q[12])),
    ("attention_affine", 12, 34),
    ("attention_product", 11, 34),
    ("attention_residual", 11, 34),
    ("ffn_energy_coordinate", 10, math.log2(2**68*64*(2/25)/COMMUTED_Q[11])),
    ("ffn_inverse_root", 6, math.log2(4*COMMUTED_Q[6])),
    ("ffn_affine", 6, 34),
    ("gate", 5, 36),
    *CHECKPOINTS[6:],
)


def check_plans(run, *, schema=SCHEMA):
    require(run["schema"] == schema and set(run["plans"]) == set(ARMS)
            and all(type(q) is int for q in (*run["q"], *run["p"])), "wrong restored-layer receipt")
    shapes = {}
    hidden_scale = round(scale_geometry()["boosted"]["hidden_log_scale"], 9)
    for i, (arm, q, levels, checkpoints) in enumerate(zip(
        ARMS, BASES.values(), ((13, 6, 1), (13, 7, 1)),
        (SEQUENTIAL_CHECKPOINTS, COMMUTED_CHECKPOINTS), strict=True,
    )):
        plan, relin = run["plans"][arm], len(q)-1
        caps = expected_caps()
        if i == 1:
            caps.update({pow(5, d, 2*DEGREE): 16 for d in RMS_ROTATIONS})
        require(tuple(plan["q"]) == q and tuple(plan["p"]) == P and plan["boost"] == 4
                and all(type(p) is int for p in (*plan["q"], *plan["p"]))
                and plan["galois_key_levels"] == {str(k): v for k, v in caps.items()}
                and plan["relinearization_level"] == relin, "wrong RLWE basis, boost or key cap union")
        for stage, level in zip(("attention", "projection", "down"), levels, strict=True):
            require((plan[f"{stage}_level"], plan[f"{stage}_diagonals"]) == (level, 64), "wrong matched transform")
        prepared = sum(64*DEGREE*8*(level+2) for level in levels)
        require(plan["prepared_coefficient_bytes"] == prepared and plan["preparation_ns"] > 0, "wrong prepared footprint")
        keys, coefficient_bytes, key_bytes = inventory(caps, 1, relin)
        qp = math.prod((*q, *P))
        require(plan["qp_product_decimal"] == str(qp), "published exact QP product changed")
        request = REQUEST_BYTES - 2*(DEGREE+1)*8*(len(BOOSTED_Q)-len(q))
        shapes[arm] = dict(inventory=keys, checkpoints=checkpoints, serialized_key_bytes=key_bytes,
                           coefficient_key_bytes=coefficient_bytes, prepared_coefficient_bytes=prepared,
                           rns_rows=sum(k["rns_digits"] for k in keys), request_bytes=request,
                           roundtrip_bytes=request+RESPONSE_BYTES, modeled_hidden_log_scale=hidden_scale,
                           exact_qp_product=str(qp), exposed_qp_log2=round(math.log2(qp), 9))
    return shapes


def inspect_row(row, shape):
    require((row["request_bytes"], row["response_bytes"]) == (shape["request_bytes"], RESPONSE_BYTES),
            "wrong native wire size")
    misses = []
    for check, contract in zip(row["checkpoints"], shape["checkpoints"], strict=True):
        require(finite_nonnegative(check["max_absolute_error"]), "nonfinite physical checkpoint")
        if not check_checkpoint(check, contract):
            misses.append(contract[0])
    joins = row.get("local_joins", {})
    require(set(joins) == ({"attention", "ffn"} if row["arm"] == "commuted" else set()), "wrong local product scope")
    for result in joins.values():
        peak, rms = result["maximum"], result["rms"]
        require(finite_nonnegative(peak) and finite_nonnegative(rms) and rms <= peak + 1e-15, "invalid local product error")
    squared, energy, relative = (row[k] for k in ("original_squared_error", "original_energy", "original_relative"))
    require(all(map(finite_nonnegative, (squared, energy, relative))) and energy > 0
            and math.isclose(relative, math.sqrt(squared)/max(2**-20, math.sqrt(energy)), rel_tol=1e-12),
            "invalid original-model comparison")
    if relative > .15:
        misses.append("original_relative")
    require(row["pass"] is (not misses), "recorded sample status differs from the replayed gates")
    return misses


def replay(qualification, process, *, failed=False, check_source=False, binary=None):
    run, receipt, _, _ = read_receipt(qualification, process, "qualification", "088", fixture=FIXTURE, degree=DEGREE,
                                      primes=BOOSTED_Q, special=P, completed=not failed)
    require(json.loads(process.read_bytes())["command"] == COMMAND, "unexpected qualification executable")
    if check_source:
        require(run["source_sha256"] == source_digest(RESTORED_LAYER_SOURCES), "restored-layer source changed")
    if binary is not None:
        require(run["binary_sha256"] == digest(binary.read_bytes()), "restored-layer executable changed")
    shapes = check_plans(run)
    rows, ids, failures = {a: [] for a in ARMS}, set(), []
    require(len(run["blocks"]) == 2, "expected two fresh paired key draws")
    for draw, block in enumerate(run["blocks"]):
        order = ARMS if draw == 0 else ARMS[::-1]
        require(block["draw"] == draw and tuple(block["order"]) == order, "wrong key draw or pair order")
        require(block["inventory"] == {a: shapes[a]["inventory"] for a in ARMS}
                and block["key_bytes"] == {a: shapes[a]["serialized_key_bytes"] for a in ARMS}, "realized key closure changed")
        require(len(block["samples"]) == 2*len(QUALIFICATION), "missing paired evaluations")
        for i, token in enumerate(QUALIFICATION):
            for arm, row in zip(order, block["samples"][2*i:2*i+2], strict=True):
                require(row["arm"] == arm and row["token"] == token, "wrong paired token")
                fingerprint = bytes.fromhex(row["input_sha256"])
                require(len(row["input_sha256"]) == 64 and len(fingerprint) == 32 and fingerprint not in ids,
                        "wrong or reused ciphertext input identity")
                ids.add(fingerprint)
                misses = inspect_row(row, shapes[arm])
                if misses:
                    failures.append(dict(draw=draw, arm=arm, token=token, gates=misses))
                rows[arm].append(row)
    results = {}
    for arm, samples in rows.items():
        aggregate = math.sqrt(math.fsum(s["original_squared_error"] for s in samples)
                              / math.fsum(s["original_energy"] for s in samples))
        if aggregate > .05:
            failures.append(dict(arm=arm, aggregate_original_relative=aggregate))
        results[arm] = dict(samples=len(samples), sampled_passes=sum(s["pass"] for s in samples),
                            aggregate_original_relative=aggregate,
                            worst_original_relative=max(s["original_relative"] for s in samples),
                            stage_maxima={stage: max(s["checkpoints"][i]["max_absolute_error"] for s in samples)
                                          for i, (stage, _, _) in enumerate(shapes[arm]["checkpoints"])})
    require(bool(failures) == failed, "recorded completion differs from the frozen gates")
    local = {stage: {metric: max(s["local_joins"][stage][metric] for s in rows["commuted"])
                     for metric in ("maximum", "rms")} for stage in ("attention", "ffn")}
    deployment = {a: {k: v for k, v in shape.items() if k not in ("inventory", "checkpoints")} for a, shape in shapes.items()}
    control, candidate = (deployment[a] for a in ARMS)
    return dict(schema="mollu/batch-088/restored-commuted-layer-replay/v1", qualification_sha256=receipt,
                qualification_passed=not failed, key_draws=2, plaintext_pairs=len(ids)//2, encrypted_inputs=len(ids),
                qualification=results, local_join_maxima=local, qualification_violations=failures, deployments=deployment,
                key_ratio=candidate["serialized_key_bytes"]/control["serialized_key_bytes"],
                total_wire_ratio=candidate["roundtrip_bytes"]/control["roundtrip_bytes"], timing_eligible=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stem = ROOT / "benchmarks/batch-088-restored-commuted"
    parser.add_argument("--qualification", type=Path, default=Path(f"{stem}-qualification.json"))
    parser.add_argument("--process", type=Path, default=Path(f"{stem}-qual-process.json"))
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--failure", action="store_true")
    parser.add_argument("--check-current-sources", action="store_true")
    args = parser.parse_args()
    result = replay(args.qualification, args.process, failed=args.failure, check_source=args.check_current_sources,
                    binary=args.binary)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
