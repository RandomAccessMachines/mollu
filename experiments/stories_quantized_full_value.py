"""Independent exact replay of the Batch 130 prepared 64-feature attention cut."""

import argparse
from fractions import Fraction
import json
from math import prod
from pathlib import Path
from statistics import median

from experiments.stories_categorical_cubic import (
    B102,
    ROOT,
    archived,
    emit,
    folded_words,
)
from experiments.stories_field_bridge import (
    BASE_SOURCES,
    BLIND,
    DEEP,
    P,
    Q,
    RGSW,
    SOURCE_ADDITIONS,
    SWITCH,
    VALUES,
    add_hash,
    check_keys,
    digest,
)
from experiments.stories_prepared_cubic import row_at_address


FIELD_PAIRS = ((193, 337), (241, 257))
FIELDS = tuple(p for pair in FIELD_PAIRS for p in pair)
CRT_PRODUCT = prod(FIELDS)
WEIGHT_SHIFT = 27
DENOMINATOR = 1 << (57 - WEIGHT_SHIFT)
FEATURES, FEATURE_BLOCK_WIDTH, HEADS = 64, 4, 8
BLOCKS = FEATURES // FEATURE_BLOCK_WIDTH
TOKEN_PAIRS = ((259, 421), (423, 111), (416, 457), (346, 62))
ARMS = ("separate", "bundle")
GATE = Fraction(1, 2000)
ADDRESS_RADIUS = 10
SHORT_BYTES, RLWE_BYTES = 5056, 131390
SOURCES = (
    BASE_SOURCES + SOURCE_ADDITIONS[128] + ("stories_quantized_full_value_test.go",)
)
RAW = ROOT / "benchmarks/batch-130-quantized-full-value-raw.json"


def rounded_weights(gap, u, v):
    return tuple(
        round(Fraction((u - v) * gap**k * 512 ** (3 - k), 1 << WEIGHT_SHIFT))
        for k in range(4)
    )


def centered(value, modulus):
    return (value + modulus // 2) % modulus - modulus // 2


def centered_crt(words):
    return centered(
        sum(
            word * (CRT_PRODUCT // p) * pow(CRT_PRODUCT // p, -1, p)
            for word, p in zip(words, FIELDS, strict=True)
        ),
        CRT_PRODUCT,
    )


def load(path):
    def reject_constant(value):
        raise ValueError(f"nonfinite JSON value {value} in {path}")

    return json.loads(path.read_bytes(), parse_constant=reject_constant)


def validate_profile(raw, fixture, binary):
    if (
        raw["schema"] != "mollu/batch-130/quantized-full-value/v1"
        or raw["fixture_sha256"] != digest(fixture)
        or raw["sources_sha256"]
        != {name: digest(ROOT / "experiments/quantized" / name) for name in SOURCES}
        or (binary is not None and raw["binary_sha256"] != digest(binary))
        or (raw["gomaxprocs"], raw["gogc"], raw["gomemlimit"]) != (2, "100", "2000MiB")
    ):
        raise ValueError("detached Batch 130 source, fixture, binary or environment")
    add_hash(raw["binary_sha256"], set())
    params = {
        "q": Q,
        "aux": P,
        "source_degree": 2048,
        "target_degree": 8192,
        "field_pairs": [list(pair) for pair in FIELD_PAIRS],
        "weight_shift": WEIGHT_SHIFT,
        "denominator": DENOMINATOR,
        "features": FEATURES,
        "feature_block_width": FEATURE_BLOCK_WIDTH,
        "gadget_base_bits": [11, 9],
        "gadget_digits": [3, 5],
        "values_sha256": digest(VALUES),
    }
    if raw["parameters"] != params or [draw["draw"] for draw in raw["draws"]] != [0, 1]:
        raise ValueError("unexpected parameter profile or key blocks")


def nonnegative_integer(value, minimum=0):
    return type(value) is int and value >= minimum


def wire_objects(receipts, expected, seen):
    actual = [(r["field"], r["name"], r["serialized_bytes"]) for r in receipts]
    if actual != expected:
        raise ValueError("incomplete field-specific serialized material")
    for r in receipts:
        if r.get("galois_element", 0) != 0:
            raise ValueError("an operand was recorded as a Galois key")
        add_hash(r["sha256"], seen)
    return sum(n for _, _, n in expected)


def check_phase(stage, p, wants):
    words, phases = stage["words"], stage["phases"]
    if (
        (stage["scale"], stage["level"]) != (-Q % p, 0)
        or len(words) != len(wants)
        or len(phases) != len(wants)
        or not all(nonnegative_integer(x) and x < Q for x in phases)
        or not all(nonnegative_integer(w) and w < p for w in words)
    ):
        raise ValueError("malformed selected coefficient phases or metadata")
    decoded = [((2 * p * x + Q) // (2 * Q)) % p for x in phases]
    if words != decoded:
        raise ValueError(
            "backend decode disagrees with independent nearest integer phase read"
        )
    wanted = [w % p for w in wants]
    errors = [
        centered(p * x - Q * w, p * Q) for x, w in zip(phases, wanted, strict=True)
    ]
    mismatches = sum(got != want for got, want in zip(words, wanted, strict=True))
    return mismatches, max(map(abs, errors))


def dot(x, y):
    return sum(a * b for a, b in zip(x, y, strict=True))


def model_reference(case, table, addresses, nominal, radius=ADDRESS_RADIUS):
    u, v, gaps, target = (case[k] for k in ("u", "v", "gaps", "real_target"))
    if (
        len(u) != HEADS
        or len(v) != HEADS
        or len(gaps) != HEADS
        or len(target) != FEATURES
        or any(len(row) != FEATURES for side in (u, v) for row in side)
    ):
        raise ValueError("wrong B109 unary fixture shape")
    coeffs = [row_at_address(table, addr) for addr in addresses]
    choices = [
        {tuple(row_at_address(table, addr + d)) for d in range(-radius, radius + 1)}
        for addr in nominal
    ]
    weighted = [[] for _ in range(HEADS)]
    means, output = [], []
    rounding_peak, window_peak = Fraction(0), Fraction(0)
    for feature, real in enumerate(target):
        exact_mean = sum(u[h][feature] + v[h][feature] for h in range(HEADS)) << 43
        rounded_mean = exact_mean // (1 << WEIGHT_SHIFT)
        means.append(rounded_mean)
        low = high = total = rounded_mean
        original = exact_mean
        for h, g in enumerate(gaps):
            weights = rounded_weights(g, u[h][feature], v[h][feature])
            term = dot(coeffs[h], weights)
            weighted[h].append(term)
            total += term
            original += (u[h][feature] - v[h][feature]) * sum(
                c * g**k * 512 ** (3 - k) for k, c in enumerate(coeffs[h])
            )
            possibilities = [dot(row, weights) for row in choices[h]]
            low += min(possibilities)
            high += max(possibilities)
        output.append(total)
        rounding_peak = max(
            rounding_peak,
            abs(Fraction(total, DENOMINATOR) - Fraction(original, 1 << 57)),
        )
        window_peak = max(
            window_peak,
            *(abs(Fraction(end, DENOMINATOR) - Fraction(real)) for end in (low, high)),
        )
    return coeffs, weighted, means, output, rounding_peak, window_peak


def block_slice(values, block, width=FEATURE_BLOCK_WIDTH):
    offset = block * width
    return values[offset : offset + width]


def assess_arm(
    arm, mean, coeffs, weighted, expected, target, mode, seen, width=FEATURE_BLOCK_WIDTH
):
    blocks = FEATURES // width
    if (
        (
            arm["name"],
            arm["lookup_rotations"],
            arm["ring_switches"],
            arm["external_products"],
        )
        != (ARMS[mode], 64 >> mode, 64 >> mode, 64 * blocks)
        or any(
            not nonnegative_integer(arm[k], 1)
            for k in ("online_cpu_ns", "online_wall_ns", "online_allocated_bytes")
        )
        or not nonnegative_integer(arm["online_gc_cycles"])
    ):
        raise ValueError("wrong path operations or invalid timing observation")
    issued = wire_objects(
        arm["serialized_outputs"],
        [
            (p, "output" if blocks == 1 else f"output-{b}", RLWE_BYTES)
            for p in FIELDS
            for b in range(blocks)
        ],
        seen,
    )
    if issued != arm["output_wire_bytes"]:
        raise ValueError("inconsistent encrypted output wire size")
    wrong = {
        "lookup": 0,
        "weighted": 0,
        "final": 0,
        "phase_sum": 0,
        "crt": 0,
        "real_gate": 0,
    }
    peaks = {k: [0] * len(FIELDS) for k in ("lookup", "weighted", "final")}
    for head, c, values in zip(arm["heads"], coeffs, weighted, strict=True):
        for i, (p, tiles, rows) in enumerate(
            zip(FIELDS, head["lookup"], head["weighted"], strict=True)
        ):
            for tile, stage in zip(range(2), tiles, strict=True):
                bad, peak = check_phase(stage, p, c[2 * tile : 2 * tile + 2])
                wrong["lookup"] += bad
                peaks["lookup"][i] = max(peaks["lookup"][i], peak)
            for block, stage in zip(range(blocks), rows, strict=True):
                bad, peak = check_phase(stage, p, block_slice(values, block, width))
                wrong["weighted"] += bad
                peaks["weighted"][i] = max(peaks["weighted"][i], peak)
    field_rows = []
    for i, (p, rows) in enumerate(zip(FIELDS, arm["final"], strict=True)):
        field_words = []
        for block, stage in zip(range(blocks), rows, strict=True):
            bad, peak = check_phase(stage, p, block_slice(expected, block, width))
            wrong["final"] += bad
            peaks["final"][i] = max(peaks["final"][i], peak)
            predicted = [
                (
                    phase
                    + sum(h["weighted"][i][block]["phases"][j] for h in arm["heads"])
                )
                % Q
                for j, phase in enumerate(mean[i][block]["phases"])
            ]
            wrong["phase_sum"] += sum(
                a != b for a, b in zip(predicted, stage["phases"], strict=True)
            )
            field_words.extend(stage["words"])
        field_rows.append(field_words)
    reconstructed = [centered_crt(row) for row in zip(*field_rows, strict=True)]
    wrong["crt"] = sum(a != b for a, b in zip(reconstructed, expected, strict=True))
    errors = [
        abs(Fraction(a, DENOMINATOR) - Fraction(t))
        for a, t in zip(reconstructed, target, strict=True)
    ]
    wrong["real_gate"] = sum(error > GATE for error in errors)
    return {
        "wrong": wrong,
        "peak_phase_error_numerator_by_field": peaks,
        "max_real_error": str(max(errors)),
        "real_error_peak_feature": errors.index(max(errors)),
        "crt_mismatches": [
            {"feature": f, "expected": want, "actual": got}
            for f, (want, got) in enumerate(zip(expected, reconstructed, strict=True))
            if want != got
        ],
        **{
            k: arm[k]
            for k in (
                "online_cpu_ns",
                "online_wall_ns",
                "online_allocated_bytes",
                "online_gc_cycles",
                "output_wire_bytes",
            )
        },
    }


def replay(raw_path, binary=None):
    fixture = archived(B102)
    raw, base, values = (load(p) for p in (raw_path, fixture, VALUES))
    validate_profile(raw, fixture, binary)
    if (
        values["schema"] != "mollu/b109/modular-value-fixture/v1"
        or values["b102_sha256"] != raw["fixture_sha256"]
        or (values["gap_frac"], values["value_frac"]) != (9, 13)
        or len(values["cases"]) != 2
    ):
        raise ValueError("detached B109 fixture")
    table = folded_words(base)
    gap_words = {p["label"]: p["gap_word"] for p in base["probes"]}
    seen, observations = set(), []
    for draw in raw["draws"]:
        index = draw["draw"]
        check_keys(
            draw["keys"],
            [
                ("ring-switch", 0, SWITCH),
                ("blind-rotation", 0, BLIND),
                ("blind-rotation", 1, DEEP),
            ],
            seen,
        )
        fixtures = {tuple(c["tokens"]): c for c in values["cases"][index]}
        for j, (packet, tokens) in enumerate(
            zip(draw["probes"], TOKEN_PAIRS, strict=True)
        ):
            if (
                tuple(packet["tokens"]) != tokens
                or packet["first_arm"] != (index + j) % 2
                or not nonnegative_integer(packet["prepare_cpu_ns"], 1)
            ):
                raise ValueError("wrong paired execution order or preparation time")
            check_keys(
                packet["inputs"],
                [(f"gap-{h}", 0, SHORT_BYTES) for h in range(HEADS)],
                seen,
            )
            payload = wire_objects(
                packet["prepared_operands"],
                [
                    (p, name, size)
                    for p in FIELDS
                    for name, size in [(f"mean-{b}", RLWE_BYTES) for b in range(BLOCKS)]
                    + [
                        (f"operand-{h}-{b}-{tile}", RGSW)
                        for h in range(HEADS)
                        for b in range(BLOCKS)
                        for tile in range(2)
                    ]
                ],
                seen,
            )
            if packet["prepared_input_bytes"] != payload + HEADS * SHORT_BYTES:
                raise ValueError("wrong issued input bytes")
            arms = packet["arms"]
            if len(arms) != len(ARMS):
                raise ValueError("missing paired arm")
            addresses = [h["address"] for h in arms[0]["heads"]]
            if len(addresses) != HEADS or any(
                type(a) is not int or not -1024 <= a < 1024 for a in addresses
            ):
                raise ValueError("invalid padded table address")
            if addresses != [h["address"] for h in arms[1]["heads"]]:
                raise ValueError(
                    "physical arms received different rounded short inputs"
                )
            fixture_case = fixtures[tokens]
            words = [
                gap_words[f"model:{tokens[0]}:{tokens[1]}:{h}"] for h in range(HEADS)
            ]
            if fixture_case["gaps"] != [
                round(Fraction(word, 1 << 31)) for word in words
            ]:
                raise ValueError(
                    "native integer gap differs from the pinned short input"
                )
            nominal = [word >> 35 for word in words]
            coeffs, head_values, means, expected, round_peak, window_peak = (
                model_reference(fixture_case, table, addresses, nominal)
            )
            expected_errors = [
                abs(Fraction(z, DENOMINATOR) - Fraction(y))
                for z, y in zip(expected, fixture_case["real_target"], strict=True)
            ]
            shared_gate = {
                "mean": 0,
                "address_window": sum(
                    abs(a - b) > ADDRESS_RADIUS
                    for a, b in zip(addresses, nominal, strict=True)
                ),
                "centered_range": sum(abs(2 * z) >= CRT_PRODUCT for z in expected),
                "reference_window": int(window_peak > GATE),
            }
            mean_peaks = []
            for p, rows in zip(FIELDS, packet["mean"], strict=True):
                errors = [
                    check_phase(s, p, block_slice(means, b))
                    for b, s in zip(range(BLOCKS), rows, strict=True)
                ]
                shared_gate["mean"] += sum(bad for bad, _ in errors)
                mean_peaks.append(max(peak for _, peak in errors))
            results = [
                assess_arm(
                    arm,
                    packet["mean"],
                    coeffs,
                    head_values,
                    expected,
                    fixture_case["real_target"],
                    mode,
                    seen,
                )
                for mode, arm in enumerate(arms)
            ]
            observations.append(
                {
                    "draw": index,
                    "tokens": tokens,
                    "first_arm": packet["first_arm"],
                    "prepared_input_bytes": packet["prepared_input_bytes"],
                    "prepare_cpu_ns": packet["prepare_cpu_ns"],
                    "expected_numerator_range": [min(expected), max(expected)],
                    "additional_rounding_max_error": str(round_peak),
                    "expected_model_max_error": str(max(expected_errors)),
                    "expected_address_window_max_error": str(window_peak),
                    "max_address_displacement": max(
                        abs(a - b) for a, b in zip(addresses, nominal, strict=True)
                    ),
                    "mean_peak_phase_error_numerator_by_field": mean_peaks,
                    "shared_wrong": shared_gate,
                    "arms": dict(zip(ARMS, results, strict=True)),
                }
            )
    gates = {
        name: all(
            not any(p["shared_wrong"].values())
            and not any(p["arms"][name]["wrong"].values())
            for p in observations
        )
        for name in ARMS
    }
    cpu_ratios = [
        Fraction(
            p["arms"]["bundle"]["online_cpu_ns"], p["arms"]["separate"]["online_cpu_ns"]
        )
        for p in observations
    ]
    return {
        "schema": "mollu/batch-130/quantized-full-value-replay/v1",
        "raw_sha256": digest(raw_path),
        "fields": FIELDS,
        "crt_product": CRT_PRODUCT,
        "denominator": DENOMINATOR,
        "phase_error_denominator": Q,
        "max_real_error_gate": str(GATE),
        "accuracy_pass": gates,
        "median_online_cpu_ns": {
            name: median(p["arms"][name]["online_cpu_ns"] for p in observations)
            for name in ARMS
        },
        "median_online_cpu_bundle_over_separate": float(median(cpu_ratios)),
        "median_online_cpu_ratio_by_key_draw": [
            float(
                median(
                    r
                    for r, p in zip(cpu_ratios, observations, strict=True)
                    if p["draw"] == d
                )
            )
            for d in range(2)
        ],
        "median_prepare_cpu_ns": median(p["prepare_cpu_ns"] for p in observations),
        "deployed_key_bytes": {"separate": SWITCH + BLIND, "bundle": SWITCH + DEEP},
        "observations": observations,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--require-arm", choices=(*ARMS, "both"))
    args = parser.parse_args()
    report = replay(args.raw, args.binary)
    emit(report)
    if args.require_arm is not None:
        required = ARMS if args.require_arm == "both" else (args.require_arm,)
        if any(not report["accuracy_pass"][name] for name in required):
            raise SystemExit("required arm failed the Batch 130 accuracy gate")


if __name__ == "__main__":
    main()
