"""Replay optimistic server-gap rounding and the subsequent complete projection."""

from collections import Counter
from fractions import Fraction
import json

from experiments.stories_categorical_cubic import B102, ROOT, archived, emit
from experiments.stories_digit_lookup import digest
from experiments.stories_modular_value import exact_expected


B106 = ROOT / "benchmarks/batch-106-raised-cubic-raw.json"
B109 = ROOT / "benchmarks/batch-109-modular-value-fixture.json"
GATE = Fraction(1, 2000)


def maximum_feature_error(values, denominator, target):
    errors = [abs(Fraction(x, denominator)-Fraction(y)) for x, y in zip(values, target, strict=True)]
    index = max(range(len(errors)), key=errors.__getitem__)
    return errors[index], index


def replay():
    fixture = archived(B102)
    f, source, projection = (json.loads(p.read_bytes()) for p in (fixture, B106, B109))
    if (source["fixture_sha256"] != digest(fixture) or source["modes"] != ["d2", "d3"]
            or source["log2_lwe_sigma"] != -15 or projection["b102_sha256"] != digest(fixture)
            or projection["b106_sha256"] != digest(B106) or projection["gap_frac"] != 9 or projection["value_frac"] != 13):
        raise ValueError("unexpected gap geometry or detached fixtures")
    words = {probe["label"]: probe["gap_word"] for probe in f["probes"]}
    model_labels = {tuple(case["tokens"]): case["probes"] for case in f["model_pairs"]}
    denominator = 1 << 57
    output_draws = []
    for draw, (source_draw, cases) in enumerate(zip(source["draws"], projection["cases"], strict=True)):
        if source_draw["draw"] != draw or len(cases) != 9 or len(source_draw["probes"]) != 94:
            raise ValueError("wrong draw or case roster")
        nominal, recovered, lookup, counts = {}, {}, {}, Counter()
        for row in source_draw["probes"]:
            label = row["label"]
            word = words[label] << 18
            noisy_phase = word+row["input_noise"]
            if abs(noisy_phase) >= 1 << 63 or label in recovered:
                raise ValueError("duplicate probe or torus phase wrap")
            nominal[label] = round(Fraction(word, 1 << 49))
            recovered[label] = round(Fraction(noisy_phase, 1 << 49))
            lookup[label] = row["modes"][1]["table_words"]
            counts[recovered[label]-nominal[label]] += 1
        records = []
        for case in cases:
            labels = model_labels[tuple(case["tokens"])]
            if ([nominal[label] for label in labels] != case["gaps"]
                    or [lookup[label] for label in labels] != case["coefficients"]):
                raise ValueError("detached projected case")
            noisy = [recovered[label] for label in labels]
            control = exact_expected(case, 9)
            candidate = exact_expected(dict(case, gaps=noisy), 9)
            control_error, _ = maximum_feature_error(control, denominator, case["real_target"])
            rounded_error, feature = maximum_feature_error(candidate, denominator, case["real_target"])
            drift = max(abs(x-y) for x, y in zip(control, candidate, strict=True))
            records.append({"tokens": case["tokens"], "nominal_gaps": case["gaps"], "nearest_phase_gaps": noisy,
                            "heads_unchanged": sum(a == b for a, b in zip(case["gaps"], noisy, strict=True)),
                            "nominal_max_absolute_error": str(control_error), "rounded_max_absolute_error": str(rounded_error),
                            "worst_rounded_feature": feature, "maximum_added_drift": str(Fraction(drift, denominator)),
                            "passes_projected_gate": rounded_error <= GATE})
        output_draws.append({"draw": draw, "strict_gap_matches": counts[0],
                             "all_gap_slips": {str(k): v for k, v in sorted(counts.items())}, "model_cases": records})
    model_cases = [c for d in output_draws for c in d["model_cases"]]
    return {"schema": "mollu/batch-116/noisy-gap-projection/v1", "fixture_sha256": digest(fixture), "b106_sha256": digest(B106),
            "b109_sha256": digest(B109), "torus_gap_step_words": 1 << 49, "lwe_sigma_torus_words": 1 << 49,
            "feature_gate": str(GATE), "draws": output_draws, "projected_cases": len(model_cases),
            "projected_passes": sum(r["passes_projected_gate"] for r in model_cases),
            "strict_model_gap_matches": sum(r["heads_unchanged"] for r in model_cases),
            "strict_gap_matches": sum(d["strict_gap_matches"] for d in output_draws),
            "projected_peak_error": str(max(Fraction(r["rounded_max_absolute_error"]) for r in model_cases))}


if __name__ == "__main__":
    emit(replay())
