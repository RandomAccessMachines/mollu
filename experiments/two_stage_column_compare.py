"""Verify the frozen scalar-column comparisons and replay paired metrics."""

import argparse
from hashlib import sha256
import json
from math import isfinite, prod
from pathlib import Path
from statistics import median, quantiles

from experiments.centered_digits import ROOT
from experiments.rns_joint import is_prime

FRESH_ARMS = (
    "bgv-108-drop-sparse",
    "std-116-s25-drop-sparse",
    "std-116-s25-sparse",
    "bgv-116-drop-sparse",
)
PREFIX_ARMS = ("bgv-108-drop-sparse", "std-124-prefix-early-sparse", "ci-128-s38-early-sparse")
EQUAL_ARMS = ("bgv-108-drop-sparse", "std-120-s25p58-drop-sparse", "ci-120-s25p58-drop-sparse")
HALF_ARMS = ("bgv-n4096-106-drop", "std-n4096-two-drops", "ci-n4096-two-drops", "std-120-s25p58-drop-sparse")
THREE_ORDERS = ((0, 1, 2), (2, 1, 0), (1, 2, 0), (0, 2, 1))
FOUR_ORDERS = ((0, 1, 3, 2), (1, 2, 0, 3), (2, 3, 1, 0), (3, 0, 2, 1))
PROTOCOLS = {
    "confirmation": (FRESH_ARMS, FOUR_ORDERS, ((0, 1), (0, 2), (3, 1), (3, 2))),
    "prefix-followup": (PREFIX_ARMS, THREE_ORDERS, ((0, 1), (0, 2))),
    "equal-footprint-followup": (EQUAL_ARMS, THREE_ORDERS, ((0, 1), (0, 2))),
    "half-ring-comparison": (HALF_ARMS, FOUR_ORDERS, ((0, 1), (0, 2), (0, 3))),
}
PROFILE_FIELDS = ("q", "p", "t", "ring_type", "input_scale", "secret_sampler", "error_sampler",
                  "hidden_drop", "output_drop", "output_level", "output_degree", "evaluation_bank_bytes")
TIMES = ("layout_encode_encrypt_ns", "first_stage_ns", "second_stage_ns", "decrypt_decode_release_ns")
ERRORS = ("maximum_hidden_raw_error", "maximum_output_raw_error")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def ciphertext_size(n, degree, level):
    return 286 + (degree + 1) * (8 + (level + 1) * (8 * n + 8))


def validate(data):
    if (data["schema"], data["fixture_sha256"], data["model_sha256"],
        data["timing_eligibility"], data["gomaxprocs"]) != (
        "mollu/batch-047/columns/v1", digest(ROOT / "benchmarks/batch-047-columns-fixture.json"),
        digest(ROOT / "benchmarks/batch-046-learned-two-stage-model.json"), "diagnostic", 1
    ):
        raise ValueError("incompatible comparison header")
    arms, orders, _ = PROTOCOLS[data["cohort"]]
    positions = [(key, pos, arms[arm]) for key, order in enumerate(orders) for pos, arm in enumerate(order)]
    blocks = {name: [] for name in arms}
    for row, (key, pos, name) in zip(data["observations"], positions, strict=True):
        if (row["key_block"], row["order_position"], row["profile"]) != (key, pos, name):
            raise ValueError("observed order differs from the frozen order")
        degree = 4096 if name in HALF_ARMS[:3] else 8192
        if (row["degree"], row["queries"], row["slots"], row["input_ciphertexts"], row["output_ciphertexts"],
            row["output_degree"], row["evaluation_bank_bytes"]) != (
                degree, 512, 512, 64, 10, 4, 0
        ):
            raise ValueError("incorrect scalar-column geometry")
        want_ring = "ConjugateInvariant" if name.startswith("ci-") else "Standard"
        want_t = 147457 if name.startswith("bgv-") else None
        if row["ring_type"] != want_ring or row["t"] != want_t:
            raise ValueError("incorrect secret ring or plaintext modulus")
        input_level = 2 if name in PREFIX_ARMS[1:] or name in HALF_ARMS[1:3] else 1
        if row["p"] or len(row["q"]) != input_level + 1 or row["output_level"] != (
            input_level - row["hidden_drop"] - row["output_drop"]
        ):
            raise ValueError("incorrect modulus or retained response prefix")
        want_request = 64 * ciphertext_size(row["degree"], 1, input_level)
        want_response = 10 * ciphertext_size(row["degree"], 4, row["output_level"])
        if len(row["observations"]) != 2:
            raise ValueError("expected two timed fixture blocks")
        gate = []
        for sample in [row["warmup"], *row["observations"]]:
            if type(sample["passed"]) is not bool:
                raise ValueError("untyped accuracy gate")
            limit = 0 if row["t"] is not None else 0.25
            if any(not isfinite(sample[e]) or sample[e] < 0 for e in ERRORS):
                raise ValueError("invalid recorded error")
            if sample["passed"] != (not sample.get("failure") and all(sample[e] <= limit for e in ERRORS)):
                raise ValueError("reported error does not agree with acceptance")
            if (sample["request_serialized_bytes"], sample["response_serialized_bytes"]) != (want_request, want_response):
                raise ValueError("wire accounting differs from the realized geometry")
            if any(type(sample[k]) is not int or sample[k] <= 0 for k in TIMES) or sum(sample[k] for k in TIMES) != sample["complete_ns"]:
                raise ValueError("missing or inconsistent stage times")
            gate.append(sample["passed"])
        if row["accuracy_gate"] is not all(gate):
            raise ValueError("block accuracy gate differs from its observations")
        if blocks[name] and any(row[k] != blocks[name][0][k] for k in PROFILE_FIELDS):
            raise ValueError("profile changed across key blocks")
        blocks[name].append(row)
    if data["cohort"] == "confirmation":
        matched = [blocks[name][0] for name in FRESH_ARMS[1:]]
        for field in ("q", "p", "ring_type", "secret_sampler", "error_sampler"):
            if any(x[field] != matched[0][field] for x in matched[1:]):
                raise ValueError("same-exposure controls do not match")
    elif data["cohort"] == "prefix-followup":
        a, b = (blocks[name][0] for name in PREFIX_ARMS[:2])
        if b["q"] != [*a["q"], 65537] or b["hidden_drop"] != 1 or b["output_drop"] != 0 or any(
            a[field] != b[field] for field in ("p", "ring_type", "secret_sampler", "error_sampler")
        ):
            raise ValueError("standard CKKS is not an exact same-law prefix extension")
    elif data["cohort"] == "equal-footprint-followup":
        a, b, c = (blocks[name][0] for name in EQUAL_ARMS)
        if b["q"] != c["q"] or min(q.bit_length() for q in b["q"]) != 60 or len(
            {a["output_level"], b["output_level"], c["output_level"]}
        ) != 1 or any(row["input_scale"] != 3 * (1 << 24) for row in (b, c)):
            raise ValueError("equal-footprint comparison changed the declared width or scale")
    else:
        a, b, c, d = (blocks[name][0] for name in HALF_ARMS)
        if (a["q"] != [9007199254429697, 9007199254364161]
                or b["q"] != [288230376150876161, 8273921, 33538049]
                or c["q"] != b["q"] or any(row["output_level"] != 0 for row in (a, b, c, d))):
            raise ValueError("half-ring comparison changed its declared basis")
        for row in (a, b, c):
            if (prod(row["q"]) >= 1 << 106
                    or any(q % (4 * row["degree"]) != 1 or not is_prime(q) for q in row["q"])
                    or row["secret_sampler"] != d["secret_sampler"] or row["error_sampler"] != d["error_sampler"]):
                raise ValueError("half-ring prime or sampler check failed")
    return blocks


def arm_sample(blocks):
    timed = [sample for row in blocks for sample in row["observations"]]
    all_samples = [sample for row in blocks for sample in [row["warmup"], *row["observations"]]]
    return {
        **{k: blocks[0][k] for k in PROFILE_FIELDS},
        "accuracy_gate": all(row["accuracy_gate"] for row in blocks),
        "failed_key_blocks": [row["key_block"] for row in blocks if not row["accuracy_gate"]],
        "errors_including_warmups": {k: max(sample[k] for sample in all_samples) for k in ERRORS},
        "median_complete_ns": median(s["complete_ns"] for s in timed),
        "median_online_ns": median(s["first_stage_ns"] + s["second_stage_ns"] for s in timed),
        "median_stages_ns": {k: median(s[k] for s in timed) for k in TIMES},
        "request_serialized_bytes": timed[0]["request_serialized_bytes"],
        "response_serialized_bytes": timed[0]["response_serialized_bytes"],
        "median_setup_ns": median(row["setup_ns"] for row in blocks),
        "median_process_cpu_per_observation_ns": median(row["observation_loop_process_cpu_ns"] / 2 for row in blocks),
        "median_allocated_per_observation_bytes": median(row["observation_loop_alloc_bytes"] / 2 for row in blocks),
    }


def pair_contrast(left, right):
    arm_a, arm_b = arm_sample(left), arm_sample(right)
    pair = {"left": left[0]["profile"], "right": right[0]["profile"], "passes_both_accuracy":
            arm_a["accuracy_gate"] and arm_b["accuracy_gate"]}
    if not pair["passes_both_accuracy"]:
        return pair
    paired = [list(zip(a["observations"], b["observations"], strict=True)) for a, b in zip(left, right, strict=True)]
    def trial_ratio(a, b):
        return a["complete_ns"] / b["complete_ns"]
    ratios = [trial_ratio(a, b) for block in paired for a, b in block]
    block_medians = [median(trial_ratio(a, b) for a, b in block) for block in paired]
    byte_diff = sum(arm_a[k] - arm_b[k] for k in (
        "request_serialized_bytes", "response_serialized_bytes", "evaluation_bank_bytes"))
    pair.update({
        "whole_workload_paired_ratios": ratios, "paired_median_ratio": median(ratios),
        "paired_ratio_quartiles": quantiles(ratios, n=4, method="inclusive"),
        "paired_diff_median_ns": median(a["complete_ns"] - b["complete_ns"] for block in paired for a, b in block),
        "key_block_median_ratios": block_medians,
        "left_first_median_ratio": median(trial_ratio(a, b) for i, block in enumerate(paired)
                                          if left[i]["order_position"] < right[i]["order_position"] for a, b in block),
        "right_first_median_ratio": median(trial_ratio(a, b) for i, block in enumerate(paired)
                                           if right[i]["order_position"] < left[i]["order_position"] for a, b in block),
        "warm_and_cold_byte_difference": byte_diff,
        "diagnostic_latency_target": median(ratios) <= 0.95 and max(block_medians) < 1,
        "strict_smaller_wire": byte_diff < 0,
    })
    return pair


def verify_uniform_window(data):
    model_path = ROOT / "benchmarks/batch-046-learned-two-stage-model.json"
    if (data["schema"], data["cohort"], data["model_sha256"]) != (
        "mollu/batch-047/columns/v1", "uniform-window-witness", digest(model_path)
    ):
        raise ValueError("unexpected uniform witness")
    model = json.loads(model_path.read_bytes())
    extrema = model["fixture"]["hidden_extremal_cases"]
    values = [extrema[i]["scores"][9] for i in (1, 19)]
    if values != [-15999, 95662]:
        raise ValueError("frozen constant-batch witness changed")
    layout = [("bgv-116-drop-sparse", 1), ("bgv-116-drop-sparse", 19),
              ("std-116-s25-drop-sparse", 1), ("std-116-s25-drop-sparse", 19)]
    q = data["observations"][0]["q"]
    modulus = prod(q)
    fourth_scale = (1 << 25)**4
    gap = values[1] - values[0]
    if len(q) != 2 or gap * fourth_scale <= modulus:
        raise ValueError("no public-center obstruction at the recorded modulus")
    for row, (name, i) in zip(data["observations"], layout, strict=True):
        if (row["profile"], row["extremum"], row["expected_score_9"], row["q"], row["repeated_queries"]) != (
            name, i, extrema[i]["scores"][9], q, 512
        ) or row["p"]:
            raise ValueError("same-basis constant-batch contract changed")
        sample = row["observation"]
        if name.startswith("bgv-"):
            if not sample["passed"] or any(sample[e] != 0 for e in ERRORS):
                raise ValueError("constant BGV case fails exactness")
        elif sample["passed"] or not isfinite(sample[ERRORS[1]]) or sample[ERRORS[1]] <= 32000:
            raise ValueError("missing observed wrap failure")
    print(f"Batch 047 uniform witness needs {gap} raw units but centered Q permits {(modulus-1)//fourth_scale}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--uniform-window", action="store_true")
    args = parser.parse_args()
    source = args.receipt
    blob = source.read_bytes()
    data = json.loads(blob)
    if args.uniform_window:
        verify_uniform_window(data)
        return
    blocks = validate(data)
    arms, _, contrasts = PROTOCOLS[data["cohort"]]
    report = {"input_sha256": sha256(blob).hexdigest(), "timing_eligibility": data["timing_eligibility"],
              "arms": {k: arm_sample(v) for k, v in blocks.items()},
              "paired": [pair_contrast(blocks[arms[a]], blocks[arms[b]]) for a, b in contrasts]}
    print(json.dumps(report, allow_nan=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
