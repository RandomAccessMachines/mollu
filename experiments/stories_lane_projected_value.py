"""Verify the projected switch and the compressed prepared value receipt."""

import argparse
from fractions import Fraction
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
    BLIND,
    DEEP,
    P,
    Q,
    RGSW,
    SWITCH,
    VALUES,
    add_hash,
    check_keys,
    digest,
)
from experiments.stories_quantized_full_value import (
    ADDRESS_RADIUS,
    ARMS,
    CRT_PRODUCT,
    DENOMINATOR,
    FEATURES,
    FIELD_PAIRS,
    FIELDS,
    GATE,
    HEADS,
    RLWE_BYTES,
    SHORT_BYTES,
    SOURCES,
    TOKEN_PAIRS,
    WEIGHT_SHIFT,
    assess_arm,
    centered,
    check_phase,
    load,
    model_reference,
    nonnegative_integer,
    rounded_weights,
    wire_objects,
)


ROWS = 32
RAW = ROOT / "benchmarks/batch-131-lane-projected-value-raw.json"


def validate(raw, fixture, binary):
    sources = SOURCES + (
        "stories_lane_projection_test.go",
        "stories_lane_projected_value_test.go",
    )
    params = {
        "q": Q,
        "aux": P,
        "source_degree": 2048,
        "target_degree": 8192,
        "field_pairs": [list(ps) for ps in FIELD_PAIRS],
        "gadget_base_bits": [11, 9],
        "gadget_digits": [3, 5],
        "features": FEATURES,
        "weight_shift": WEIGHT_SHIFT,
        "projection_rows": ROWS,
        "output_stride": FEATURES,
        "values_sha256": digest(VALUES),
    }
    if (
        raw["schema"] != "mollu/batch-131/lane-projected-value/v1"
        or raw["fixture_sha256"] != digest(fixture)
        or raw["sources_sha256"]
        != {name: digest(ROOT / "experiments/quantized" / name) for name in sources}
        or (binary is not None and raw["binary_sha256"] != digest(binary))
        or (raw["gomaxprocs"], raw["gogc"], raw["gomemlimit"]) != (2, "100", "2000MiB")
        or raw["parameters"] != params
        or [draw["draw"] for draw in raw["draws"]] != [0, 1]
    ):
        raise ValueError("detached projected source, binary, fixture or parameters")
    add_hash(raw["binary_sha256"], set())


def projection_checks(arm, coeffs, mode):
    carriers = ((p,) for p in FIELDS) if mode == 0 else FIELD_PAIRS
    carriers = {prod(ps): ps for ps in carriers}
    missing = {
        (h, carrier, tile)
        for h in range(HEADS)
        for carrier in carriers
        for tile in range(2)
    }
    inherited = {}
    retained = discarded = source_peak = 0
    for row in arm["projection"]:
        h, carrier, tile = (row[k] for k in ("head", "carrier", "tile"))
        if (h, carrier, tile) not in missing:
            raise ValueError("unexpected or duplicate projected tile")
        missing.remove((h, carrier, tile))
        source, target = row["source_selected"], row["target_selected"]
        low, high = (
            row[k] for k in ("peak_retained_word_error", "peak_discarded_word_error")
        )
        if (
            len(source) != 2
            or len(target) != 2
            or any(not nonnegative_integer(x) or x >= Q for x in (*source, *target))
            or any(not nonnegative_integer(x) or x > Q // 2 for x in (low, high))
            or max(abs(centered(x - y, Q)) for x, y in zip(source, target, strict=True))
            > low
        ):
            raise ValueError("malformed source-to-target phase diagnostics")
        for p in carriers[carrier]:
            factor = carrier // p
            i = FIELDS.index(p)
            if arm["heads"][h]["lookup"][i][tile]["phases"] != [
                x * factor % Q for x in target
            ]:
                raise ValueError("field phases do not follow the projected carrier")
            inherited[h, p, tile] = [x * factor % Q for x in source]
        retained, discarded = max(retained, low), max(discarded, high)
        source_peak = max(
            source_peak,
            *(
                abs(centered(carrier * got - Q * (want % carrier), carrier * Q))
                for got, want in zip(
                    source, coeffs[h][2 * tile : 2 * tile + 2], strict=True
                )
            ),
        )
    if missing:
        raise ValueError("missing projected phase tiles")
    return inherited, {
        "max_retained_switch_word_error": retained,
        "max_discarded_switch_word_error": discarded,
        "max_inherited_phase_error_numerator": source_peak,
    }


def compare_phase_contributions(arm, mean, inherited, weights, expected):
    parts = {"inherited_and_mean": [], "selected_switch": [], "dense_and_external": []}
    for i, p in enumerate(FIELDS):
        peaks = [0, 0, 0]
        for f, output in enumerate(expected):
            source_phase = selected_phase = mean[i]["phases"][f]
            for h, head in enumerate(arm["heads"]):
                for tile in range(2):
                    src = inherited[h, p, tile]
                    dst = head["lookup"][i][tile]["phases"]
                    for lane, (a, b) in enumerate(zip(src, dst, strict=True)):
                        weight = centered(weights[h][f][2 * tile + lane], p)
                        source_phase += a * weight
                        selected_phase += b * weight
            actual_phase = arm["final"][i]["phases"][f]
            errors = (
                centered(p * (source_phase % Q) - Q * (output % p), p * Q),
                p * centered(selected_phase - source_phase, Q),
                p * centered(actual_phase - selected_phase, Q),
            )
            for j, e in enumerate(errors):
                peaks[j] = max(peaks[j], abs(e))
        for key, peak in zip(parts, peaks, strict=True):
            parts[key].append(peak)
    return parts


def arm_result(arm, mean, coeffs, weighted, expected, case, weights, mode, seen):
    stages = ("lookup_cpu_ns", "switch_cpu_ns", "fold_cpu_ns")
    if (
        any(not nonnegative_integer(arm[key], 1) for key in stages)
        or sum(arm[key] for key in stages) != arm["online_cpu_ns"]
    ):
        raise ValueError("invalid projected stage CPU decomposition")
    inherited, projection = projection_checks(arm, coeffs, mode)
    normalized = {
        **arm,
        "ring_switches": arm["projected_switches"],
        "heads": [
            {**head, "weighted": [[phase] for phase in head["weighted"]]}
            for head in arm["heads"]
        ],
        "final": [[phase] for phase in arm["final"]],
    }
    result = assess_arm(
        normalized,
        [[phase] for phase in mean],
        coeffs,
        weighted,
        expected,
        case["real_target"],
        mode,
        seen,
        width=FEATURES,
    )
    return {
        **result,
        **projection,
        **{k: arm[k] for k in stages},
        "phase_contribution_numerators_by_field": compare_phase_contributions(
            arm,
            mean,
            inherited,
            weights,
            expected,
        ),
    }


def replay(raw_path, binary=None):
    fixture = archived(B102)
    raw, base, values = (load(p) for p in (raw_path, fixture, VALUES))
    validate(raw, fixture, binary)
    if (
        values["schema"] != "mollu/b109/modular-value-fixture/v1"
        or values["b102_sha256"] != raw["fixture_sha256"]
        or (values["gap_frac"], values["value_frac"]) != (9, 13)
        or len(values["cases"]) != 2
    ):
        raise ValueError("detached projected unary fixtures")
    table = folded_words(base)
    gap_words = {p["label"]: p["gap_word"] for p in base["probes"]}
    seen, observations = set(), []
    for draw in raw["draws"]:
        index = draw["draw"]
        check_keys(
            draw["keys"],
            [("projection-row", i, SWITCH) for i in range(ROWS)]
            + [("blind-rotation", 0, BLIND), ("blind-rotation", 1, DEEP)],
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
                raise ValueError("wrong projected execution order or preparation time")
            check_keys(
                packet["inputs"],
                [(f"short-{h}", 0, SHORT_BYTES) for h in range(HEADS)],
                seen,
            )
            payload = wire_objects(
                packet["prepared_operands"],
                [
                    (p, name, size)
                    for p in FIELDS
                    for name, size in [("mean", RLWE_BYTES)]
                    + [
                        (f"operand-{h}-{tile}", RGSW)
                        for h in range(HEADS)
                        for tile in range(2)
                    ]
                ],
                seen,
            )
            if packet["prepared_input_bytes"] != payload + HEADS * SHORT_BYTES:
                raise ValueError("wrong projected prepared bytes")
            arms = packet["arms"]
            if len(arms) != 2:
                raise ValueError("missing projected comparison arm")
            addresses = [h["address"] for h in arms[0]["heads"]]
            if len(addresses) != HEADS or any(
                type(a) is not int or not -1024 <= a < 1024 for a in addresses
            ):
                raise ValueError("invalid projected table address")
            if addresses != [h["address"] for h in arms[1]["heads"]]:
                raise ValueError("candidate arms received different rounded inputs")
            case = fixtures[tokens]
            words = [
                gap_words[f"model:{tokens[0]}:{tokens[1]}:{h}"] for h in range(HEADS)
            ]
            if case["gaps"] != [round(Fraction(word, 1 << 31)) for word in words]:
                raise ValueError("projected unary input disagrees with short gap")
            nominal = [x >> 35 for x in words]
            coeffs, weighted, means, expected, rounding, window = model_reference(
                case, table, addresses, nominal
            )
            weights = [
                [rounded_weights(gap, u, v) for u, v in zip(left, right, strict=True)]
                for gap, left, right in zip(
                    case["gaps"], case["u"], case["v"], strict=True
                )
            ]
            mean = packet["mean"]
            mean_records = [
                check_phase(stage, p, means)
                for p, stage in zip(FIELDS, mean, strict=True)
            ]
            displacement = max(
                abs(a - b) for a, b in zip(addresses, nominal, strict=True)
            )
            shared = {
                "mean": sum(bad for bad, _ in mean_records),
                "address_window": int(displacement > ADDRESS_RADIUS),
                "centered_range": sum(abs(2 * x) >= CRT_PRODUCT for x in expected),
                "reference_window": int(window > GATE),
            }
            results = [
                arm_result(
                    a, mean, coeffs, weighted, expected, case, weights, mode, seen
                )
                for mode, a in enumerate(arms)
            ]
            observations.append(
                {
                    "draw": index,
                    "tokens": tokens,
                    "first_arm": packet["first_arm"],
                    "prepare_cpu_ns": packet["prepare_cpu_ns"],
                    "prepared_input_bytes": packet["prepared_input_bytes"],
                    "shared_wrong": shared,
                    "max_address_displacement": displacement,
                    "expected_numerator_range": [min(expected), max(expected)],
                    "additional_rounding_max_error": str(rounding),
                    "expected_address_window_error": str(window),
                    "arms": dict(zip(ARMS, results, strict=True)),
                }
            )
    gate = {
        name: all(
            not any(p["shared_wrong"].values())
            and not any(p["arms"][name]["wrong"].values())
            for p in observations
        )
        for name in ARMS
    }
    totals = {
        name: {
            key: median(p["arms"][name][key] for p in observations)
            for key in (
                "online_cpu_ns",
                "lookup_cpu_ns",
                "switch_cpu_ns",
                "fold_cpu_ns",
                "online_allocated_bytes",
            )
        }
        for name in ARMS
    }
    ratios = [
        Fraction(
            p["arms"]["bundle"]["online_cpu_ns"], p["arms"]["separate"]["online_cpu_ns"]
        )
        for p in observations
    ]
    return {
        "schema": "mollu/batch-131/lane-projected-value-replay/v1",
        "raw_sha256": digest(raw_path),
        "fields": FIELDS,
        "crt_product": CRT_PRODUCT,
        "denominator": DENOMINATOR,
        "phase_error_denominator": Q,
        "max_real_error_gate": str(GATE),
        "accuracy_pass": gate,
        "median_by_arm": totals,
        "median_online_cpu_bundle_over_separate": float(median(ratios)),
        "median_prepare_cpu_ns": median(p["prepare_cpu_ns"] for p in observations),
        "deployed_key_bytes": {
            "separate": ROWS * SWITCH + BLIND,
            "bundle": ROWS * SWITCH + DEEP,
        },
        "observations": observations,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--require-arm", choices=(*ARMS, "both"))
    args = parser.parse_args()
    result = replay(args.raw, args.binary)
    emit(result)
    if args.require_arm is not None:
        required = ARMS if args.require_arm == "both" else (args.require_arm,)
        if any(not result["accuracy_pass"][a] for a in required):
            raise SystemExit("required arm failed the projected 64-feature gate")


if __name__ == "__main__":
    main()
