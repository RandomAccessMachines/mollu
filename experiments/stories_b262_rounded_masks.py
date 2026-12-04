"""Prepare the native B262 rectangle and independently score its retained residues."""

import argparse
from fractions import Fraction
import json
from pathlib import Path

from experiments.execution_provenance import file_sha256, is_digest, require, sha256, strict_json
from experiments.stories_b248_quadratic_prepared import round_down_bits
from experiments import stories_b250_split_rms_energy as b250


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/262-native-rounded-mask-spec.md"
NATIVE = ROOT / "experiments/quantized/stories_b262_rounded_mask_test.go"
RAW = ROOT / "benchmarks/batch-262-native-rounded-mask-raw.json"
REPLAY = ROOT / "benchmarks/batch-262-native-rounded-mask.json"
FIELDS, ORDERED_Q, P = (14123009, 14155777), (16580609, 549755486209), 65537
UNIT = 1 << 22
VARIANTS = ("00", "10", "01", "11")
INGRESS = ("gain", "difference", "offset", "tensor", "product")
STAGES = ("merged", "residual", "square", "relinearized_square", "high_energy", "low_energy")


def prepare():
    public, records = b250.exact_inputs()
    rows = []
    for tokens, gains, features, _, _ in records:
        rows.append({
            "tokens": tokens,
            "gain": [round_down_bits(x, 23) for x in gains],
            "difference": [[round_down_bits(x, 1) for x in ds] for ds, _, _, _ in features],
            "offset": [round_down_bits(mean, 11) for _, mean, _, _ in features],
        })
    fixture = {"schema": "mollu-b262-fixture/v1", "b219_sha256": sha256(public),
               "b170_sha256": file_sha256(b250.B170), "rows": rows}
    return (json.dumps(fixture, sort_keys=True, separators=(",", ":")) + "\n").encode(), rows, records


def expected(rows, variant):
    def bump(query, feature):
        return int(query == 0 and feature < 2 and variant[feature] == "1")

    resid = [sum(gain * difference for gain, difference in zip(row["gain"], ds, strict=True))
             + b250.HEADS * (row["offset"][f] + bump(q, f))
             for q, row in enumerate(rows) for f, ds in enumerate(row["difference"])]
    energy = [sum(r * r for r in resid[q * b250.FEATURES:(q + 1) * b250.FEATURES]) - 9 * UNIT**2
              for q in range(b250.LANES)]
    return resid, energy


def rms_gates(residual, energy, records):
    errors = [Fraction()] * 4
    chart_inside = True
    for q, (_, _, feature_records, known_energy, model_energy) in enumerate(records):
        for f, (_, _, known, model) in enumerate(feature_records):
            r = Fraction(residual[q * b250.FEATURES + f], UNIT)
            errors[0] = max(errors[0], abs(r - known))
            errors[1] = max(errors[1], abs(r - model))
        normalized = (Fraction(energy[q], UNIT**2) + 64 * b250.EPSILON) / 7
        errors[2] = max(errors[2], abs(normalized - known_energy))
        errors[3] = max(errors[3], abs(normalized - model_energy))
        chart_inside &= -1 < normalized < 1
    return {"max_error_residual_prepared_model_energy_prepared_model": list(map(str, errors)),
            "energy_chart_inside": chart_inside,
            "passed": chart_inside and max(errors) <= b250.GATE}


def centered(value, modulus):
    residue = value % modulus
    return residue - modulus if 2 * residue > modulus else residue


def read_crt(left, right):
    p, q = FIELDS
    inverse = pow(p, -1, q)
    return [centered(x + p * ((y - x) * inverse % q), p * q) for x, y in zip(left, right, strict=True)]


def stage_target(stage, slot, rows, variant, resid, energies):
    q = slot % b250.LANES
    f = slot // b250.LANES % b250.FEATURES
    h = slot // (b250.LANES * b250.FEATURES)
    row = rows[q]
    gain, difference, offset = row["gain"][h], row["difference"][f][h], row["offset"][f]
    word = resid[q * b250.FEATURES + f]
    if stage == "gain":
        return gain
    if stage == "difference":
        return difference
    if stage == "offset":
        return offset
    if stage in ("tensor", "product"):
        return gain * difference
    if stage == "merged":
        return gain * difference + offset + int(q == 0 and f < 2 and variant[f] == "1")
    if stage == "residual":
        return word
    if stage in ("square", "relinearized_square"):
        return word * word
    return energies[q]


def stages(observations, names, field, rows, variant, resid, energies):
    require(tuple(entry["stage"] for entry in observations) == names, "native stage order")
    for row in observations:
        name = row["stage"]
        count, witness = row["wrong_slots"], row.get("first_wrong")
        require(type(count) is int and 0 <= count <= b250.N, "stage count bounds")
        require(row["level"] == (0 if name == "low_energy" else 1), "stage level")
        require(row["scale"] == (pow(ORDERED_Q[1], -1, field) if name == "low_energy" else 1), "stage scale")
        require((count == 0) == (witness is None), "stage witness completeness")
        if witness is not None:
            slot = witness["slot"]
            require(type(slot) is int and 0 <= slot < b250.N, "slot witness bounds")
            target = stage_target(name, slot, rows, variant, resid, energies) % field
            require(witness["expected"] == target and 0 <= witness["observed"] < field
                    and witness["observed"] != target, f"stage residue witness for {name}")


def mask_rectangle(entry):
    q0, d = ORDERED_Q
    relation_counts = ("identical_head_masks", "paired_body_projection", "square_mask_differences",
                       "fixed_relinearization_mask", "zero_mixed_high_mask", "two_component_rounding")
    require(all(entry[key] == expected_checks for key, expected_checks in zip(
        relation_counts, (3, 3, 3, 3, 2 * b250.N, 8 * b250.N), strict=True)), "incomplete mask or rounding validation")
    counts = entry["mixed_low_counts_negative_zero_positive"]
    require(len(counts) == 3 and all(type(n) is int and n >= 0 for n in counts)
            and sum(counts) == b250.N, "mixed low count bounds")
    for sign, count in ((-1, counts[0]), (1, counts[-1])):
        witness = entry["first_negative" if sign == -1 else "first_positive"]
        require((witness is None) == (count == 0), "missing mixed sign witness")
        if witness is None:
            continue
        at = witness["coordinate"]
        high_q, high_d, low = (witness[name] for name in ("high_q0", "high_d", "low_q0"))
        require(type(at) is int and 0 <= at < b250.N and len(high_q) == len(high_d) == len(low) == 4,
                "rectangle witness shape")
        require(all(0 <= word < q0 for word in high_q + low) and all(0 <= word < d for word in high_d),
                "rectangle witness bounds")
        require((high_q[3] - high_q[1] - high_q[2] + high_q[0]) % q0 == 0, "mixed high q0 witness")
        remainders = [centered(value, d) for value in high_d]
        numerator = remainders[1] + remainders[2] - remainders[0] - remainders[3]
        require(numerator == d * sign, "integer carry witness")
        require(low == [(x - r) * pow(d, -1, q0) % q0 for x, r in zip(high_q, remainders, strict=True)],
                "independent coefficient rounding witness")
        require(centered(low[3] - low[1] - low[2] + low[0], q0) == sign, "signed mixed low witness")
    return counts


def replay(raw_path, binary):
    data = strict_json(raw_path.read_bytes())
    fixture, rows, references = prepare()
    targets = {variant: expected(rows, variant) for variant in VARIANTS}
    clear = {variant: rms_gates(*targets[variant], references) for variant in VARIANTS}
    require(all(item["passed"] for item in clear.values()), "perturbed clear fixture violates the frozen gates")
    require(data["schema"] == "mollu-b262-native/v1" and data["fixture_sha256"] == sha256(fixture)
            and data["ordered_q"] == list(ORDERED_Q) and data["p"] == P
            and data["N"] == b250.N and data["draws_count"] == 2, "native scope or source fixture changed")
    require(is_digest(data["binary_sha256"]) and is_digest(data["source_revision"], 40), "native binary or source identity")
    if binary is not None:
        require(file_sha256(binary) == data["binary_sha256"], "native binary digest mismatch")
    require(len(data["draws"]) == 2, "fresh key draw count")
    all_keys, admissions = set(), []
    for index, draw in enumerate(data["draws"]):
        require(draw["draw"] == index and [row["t"] for row in draw["fields"]] == list(FIELDS), "draw or field order")
        keys = draw["keys"]
        require([row["gal"] for row in keys] == [0, pow(5, 2048, 2 * b250.N), pow(5, 4096, 2 * b250.N), 2 * b250.N - 1],
                "evaluation key identity or ordering changed")
        for key in keys:
            require(key["q_level"] == 1 and key["p_level"] == 0 and key["rows"] == 2
                    and key["expanded_bytes"] > key["seeded_bytes"] > 0
                    and is_digest(key["sha256"]) and key["sha256"] not in all_keys, "bad or repeated evaluation key")
            all_keys.add(key["sha256"])
        carries = []
        for field in draw["fields"]:
            prime = field["t"]
            frames = field["request_frame_sha256"]
            require(len(set(frames)) == len(frames) == 3 and all(is_digest(x) for x in frames), "three distinct input frames")
            require(tuple(row["variant"] for row in field["variants"]) == VARIANTS, "variant order")
            stages(field["ingress"], INGRESS, prime, rows, "00", *targets["00"])
            carries.append(mask_rectangle(field["rectangle"]))
            for case in field["variants"]:
                variant = case["variant"]
                stages(case["stages"], STAGES, prime, rows, variant, *targets[variant])
                for name, length in (("residual_query_feature_residues", b250.LANES * b250.FEATURES),
                                     ("low_energy_query_residues", b250.LANES)):
                    words = case[name]
                    require(len(words) == length and all(type(x) is int and 0 <= x < prime for x in words),
                            "native readout dimensions or field range")
                for key in ("residual_replica_misses", "low_energy_replica_misses"):
                    require(type(case[key]) is int and 0 <= case[key] < b250.N, "replica count")
        cases = []
        for label in VARIANTS:
            left, right = (next(row for row in field["variants"] if row["variant"] == label) for field in draw["fields"])
            res = read_crt(left["residual_query_feature_residues"], right["residual_query_feature_residues"])
            en = read_crt(left["low_energy_query_residues"], right["low_energy_query_residues"])
            wanted_r, wanted_e = targets[label]
            wrong_r = sum(x != y for x, y in zip(res, wanted_r, strict=True))
            wrong_e = sum(x != y for x, y in zip(en, wanted_e, strict=True))
            replicas = [left["residual_replica_misses"], right["residual_replica_misses"],
                        left["low_energy_replica_misses"], right["low_energy_replica_misses"]]
            gates = rms_gates(res, en, references)
            cases.append({"variant": label, "signed_residuals_wrong": wrong_r, "signed_energies_wrong": wrong_e,
                          "replica_misses": replicas, "numerical_gates": gates,
                          "admitted": wrong_r == wrong_e == 0 and not any(replicas) and gates["passed"]})
        admissions.append({"draw": index, "carry_counts": carries, "variants": cases,
                           "first_failed_ingress": [next((row["stage"] for row in f["ingress"] if row["wrong_slots"]), None)
                                                    for f in draw["fields"]]})
    return {"schema": "mollu-b262-replay/v1", "raw_sha256": file_sha256(raw_path),
            "spec_sha256": file_sha256(SPEC), "native_source_sha256": file_sha256(NATIVE),
            "fixture_sha256": data["fixture_sha256"], "binary_sha256": data["binary_sha256"],
            "source_revision": data["source_revision"], "clear": clear, "native": admissions,
            "all_admitted": all(case["admitted"] for draw in admissions for case in draw["variants"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    if args.fixture:
        print(prepare()[0].decode(), end="")
        return
    result = json.dumps(replay(args.raw, args.binary), sort_keys=True, indent=2) + "\n"
    if args.verify:
        require(REPLAY.read_text() == result, "B262 archive replay differs")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
