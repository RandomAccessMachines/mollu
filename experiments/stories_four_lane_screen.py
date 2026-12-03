"""Exact address geometry and conditional cost screen for a four-lane orbit."""

from fractions import Fraction

from experiments.stories_categorical_cubic import (
    B102,
    ROOT,
    archived,
    emit,
    folded_words,
)
from experiments.stories_field_bridge import RGSW, SWITCH, VALUES, digest
from experiments.stories_modular_value import CHECKPOINT_HASH
from experiments.stories_prepared_cubic import row_at_address
from experiments.stories_quantized_full_value import (
    DENOMINATOR,
    GATE,
    RLWE_BYTES,
    SHORT_BYTES,
    dot,
    load,
    model_reference,
    rounded_weights,
)


def coarse_rows(table, nominal, radius):
    return {
        tuple(row_at_address(table, 2 * (nominal // 2 + delta)))
        for delta in range(-radius, radius + 1)
    }


def witness_interval(table, entries, target, radius):
    addends = []
    mean = 0
    for gap, nominal, u, v in entries:
        weights = rounded_weights(gap, u, v)
        addends.append(
            [
                dot(row_at_address(table, 2 * (nominal // 2 + d)), weights)
                for d in range(-radius, radius + 1)
            ]
        )
        mean += (u + v) << 16
    interval = [
        mean + sum(min(row) for row in addends),
        mean + sum(max(row) for row in addends),
    ]
    error = max(abs(Fraction(x, DENOMINATOR) - target) for x in interval)
    return (
        {
            "radius": radius,
            "interval": interval,
            "peak_error": str(error),
            "passes_gate": error <= GATE,
        },
        addends,
        mean,
    )


def main():
    source = archived(B102)
    raw = load(source)
    table = folded_words(raw)
    radii = range(5, 9)
    for nominal in range(-1024, 1024):
        for r in radii:
            fine = {
                tuple(row_at_address(table, nominal + d))
                for d in range(-2 * r, 2 * r + 1)
            }
            if coarse_rows(table, nominal, r) != fine:
                raise ValueError("coarse row set disagrees with the fine row window")

    fixture = load(VALUES)
    if fixture["b102_sha256"] != digest(source):
        raise ValueError("detached offset screen")
    words = {q["label"]: q["gap_word"] for q in raw["probes"]}
    archived_peaks = {}
    for r in radii:
        peak = Fraction(0)
        for block in fixture["cases"]:
            for case in block:
                u, v = case["tokens"]
                nominal = [words[f"model:{u}:{v}:{h}"] >> 35 for h in range(8)]
                *_, error = model_reference(case, table, nominal, nominal, radius=2 * r)
                peak = max(peak, error)
        archived_peaks[str(r)] = str(peak)

    witness = load(ROOT / "benchmarks/batch-133-radius-6-witness.json")
    if witness["checkpoint_sha256"] != CHECKPOINT_HASH or witness[
        "table_sha256"
    ] != digest(source):
        raise ValueError("detached expanded-radius witness")
    entries = [
        (round(Fraction(g, 1 << 31)), g >> 35, u, v)
        for g, u, v in witness["heads_gap_word_u_v"]
    ]
    target = Fraction(float.fromhex(witness["target_binary64"]))
    trusted = load(ROOT / "benchmarks/batch-129-full-grid-r27.json")[
        "largest_reported_witness"
    ]
    r5, _, _ = witness_interval(table, entries, target, 5)
    r6, addends, mean = witness_interval(table, entries, target, 6)
    if (
        r5["interval"] != trusted["numerator_range"]
        or r5["peak_error"] != trusted["exact_error"]
        or witness["tokens"] != trusted["tokens"]
        or witness["feature"] != trusted["feature"]
        or len(entries) != 8
        or not r5["passes_gate"]
        or r6["passes_gate"]
    ):
        raise ValueError(
            "radius-6 counterexample does not extend the B129 peak witness"
        )
    deltas = witness["minimizing_offsets_at_radius_6"]
    if (
        any(not -6 <= d <= 6 for d in deltas)
        or mean + sum(row[6 + d] for row, d in zip(addends, deltas, strict=True))
        != r6["interval"][0]
    ):
        raise ValueError("wrong lower-endpoint address offsets")

    source_timing = load(
        ROOT / "benchmarks/batch-131-lane-projected-value-replay.json"
    )["median_by_arm"]["bundle"]
    target_timing = load(
        ROOT / "benchmarks/batch-132-terminal-packed-attention-replay.json"
    )["profiles"]["single"]
    emit(
        {
            "schema": "mollu/batch-133/four-lane-screen/v1",
            "checked_signed_charts": 2048,
            "checked_radii": list(radii),
            "nine_pair_window_peak": archived_peaks,
            "held_out": {
                "tokens": witness["tokens"],
                "feature": witness["feature"],
                "r5": r5,
                "r6": r6,
            },
            "modeled_bundle_rotations": 16,
            "modeled_bundle_switch_rows_per_tile": 64,
            "modeled_bundle_prepared_bytes": 32 * RGSW
            + 4 * RLWE_BYTES
            + 8 * SHORT_BYTES,
            "modeled_projected_key_bytes": 64 * SWITCH,
            "modeled_lookup_only_cpu_ns_at_same_per_rotation_cost": source_timing[
                "lookup_cpu_ns"
            ]
            / 2,
            "measured_ckks_single_online_cpu_ns": target_timing[
                "median_online_process_cpu_ns"
            ],
        }
    )


if __name__ == "__main__":
    main()
