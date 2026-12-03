"""Create and check the modular two-token projected-attention fixture."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median

from experiments.stories_masked_multivalue import CHECKPOINT_HASH, model

B102 = Path("benchmarks/batch-102-categorical-cubic-fixture.json")
B106 = Path("benchmarks/batch-106-raised-cubic-raw.json")
FIELDS = ((2114764801, 2114912257), (2277377, 2424833, 2572289))
SOURCE = Path("experiments/quantized/stories_modular_value_test.go")
SLOTS = 8192


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def exact_expected(pair, gap_frac):
    gap_scale = 1 << gap_frac
    # Evaluate each integer numerator directly in global powers, then sum heads.
    gates = [sum(a * gap**k * gap_scale**(3-k) for k, a in enumerate(row))
             for gap, row in zip(pair["gaps"], pair["coefficients"], strict=True)]
    half = 1 << (16 + 3*gap_frac)
    return [sum(half*(a+b) + g*(a-b) for a, b, g in zip(u, v, gates, strict=True))
            for u, v in zip(zip(*pair["u"], strict=True), zip(*pair["v"], strict=True), strict=True)]


def make(checkpoint, gap_frac, value_frac):
    if not 1 <= gap_frac <= 13 or not 1 <= value_frac <= 24 or digest(checkpoint) != CHECKPOINT_HASH:
        raise ValueError("incompatible public fixture or integer scale")
    import numpy as np
    from experiments.stories_categorical_cubic import confirm_fixture, folded_words

    base = json.loads(B102.read_bytes())
    confirm_fixture(base)
    fold = folded_words(base)
    raw = json.loads(B106.read_bytes())
    if raw["fixture_sha256"] != digest(B102) or raw["modes"] != ["d2", "d3"]:
        raise ValueError("incompatible lookup population")
    words = {p["label"]: p["gap_word"] for p in base["probes"]}
    _, wo, values, _, _ = model(checkpoint.read_bytes())
    projected = np.einsum("huc,whc->huw", values, wo.reshape(64, 8, 8))
    cases = []
    for draw in raw["draws"]:
        if draw["draw"] != len(cases):
            raise ValueError("missing lookup case")
        lanes = {}
        for p in draw["probes"]:
            row = p["modes"][1]
            address = row["coarse_address"]
            quotient, index = divmod(address//8, 128)
            clear = [(-1 if quotient % 2 else 1)*a for a in fold[index]]
            actual = [round(Fraction(phase, 1 << shift))
                      for phase, shift in zip(row["sample_phases"], base["torus_shifts"], strict=True)]
            if (abs(address-(words[p["label"]] >> 35)) > 10 or actual != clear
                    or actual != row["table_words"]):
                raise ValueError("lookup words outside the accepted exact-symbol recovery")
            lanes[p["label"]] = actual
        pairs = []
        for pair in base["model_pairs"]:
            previous, current = pair["tokens"]
            u, v = projected[:, previous, :], projected[:, current, :]
            target = np.array(pair["target"])[:, None]
            decoded = ((u+v)/2 + target*(u-v)).sum(axis=0)
            pairs.append({
                "tokens": pair["tokens"], "gaps": [round(Fraction(words[label], 1 << (40-gap_frac)))
                                                   for label in pair["probes"]],
                "coefficients": [lanes[label] for label in pair["probes"]],
                "u": np.rint(u*(1 << value_frac)).astype(np.int64).tolist(),
                "v": np.rint(v*(1 << value_frac)).astype(np.int64).tolist(),
                "real_target": decoded.tolist(),
            })
        cases.append(pairs)
    return {
        "schema": "mollu/b109/modular-value-fixture/v1", "b102_sha256": digest(B102), "b106_sha256": digest(B106),
        "checkpoint_sha256": CHECKPOINT_HASH, "gap_frac": gap_frac, "value_frac": value_frac,
        "fields": FIELDS, "cases": cases,
    }


def verify(fixture_path, raw_path, binary):
    fixture = json.loads(fixture_path.read_bytes())
    if (fixture["schema"] != "mollu/b109/modular-value-fixture/v1" or fixture["b102_sha256"] != digest(B102)
            or fixture["b106_sha256"] != digest(B106) or fixture["checkpoint_sha256"] != CHECKPOINT_HASH
            or tuple(map(tuple, fixture["fields"])) != FIELDS):
        raise ValueError("detached fixture")
    raw = json.loads(raw_path.read_bytes())
    if (raw["schema"] != "mollu/b109/modular-value/v1" or raw["fixture_sha256"] != digest(fixture_path)
            or raw["source_sha256"] != digest(SOURCE) or raw["go_sum_sha256"] != digest(SOURCE.with_name("go.sum"))
            or raw["trusted_stage_trace"] or raw["original_selector"]
            or (raw["gomaxprocs"], raw["gogc"], raw["gomemlimit"]) != (2, "100", "1700MiB")
            or raw["q_bit_targets"] != [53, 30, 30, 30, 30]
            or (binary and raw["binary_sha256"] != digest(binary))):
        raise ValueError("detached executable")
    primes = raw["q"] + raw["p"]
    if (len(raw["q"]) != 5 or len(raw["p"]) != 1 or len(set(primes)) != len(primes)
            or any(type(p) is not int or p % (2*SLOTS) != 1 for p in primes)
            or math.prod(primes) >= 1 << 214):
        raise ValueError("invalid common ciphertext basis")
    u, w = fixture["gap_frac"], fixture["value_frac"]
    divisor = 1 << (17+3*u+w)
    expected = [[exact_expected(p, u) for p in case] for case in fixture["cases"]]
    peak = max(abs(z) for rows in expected for row in rows for z in row)
    errors = [abs(Fraction(z, divisor)-Fraction(y))
              for pairs, rows in zip(fixture["cases"], expected, strict=True)
              for pair, row in zip(pairs, rows, strict=True) for z, y in zip(row, pair["real_target"], strict=True)]
    if max(errors) > Fraction(1, 2000):
        raise ValueError("finite accuracy gate failed")
    observations = iter(raw["observations"])
    results = []
    if [tuple(p["fields"]) for p in raw["profiles"]] != [FIELDS[1]]:
        raise ValueError("incompatible tested split")
    for profile in raw["profiles"]:
        fields = tuple(profile["fields"])
        if fields not in FIELDS or math.prod(fields) <= 2*peak:
            raise ValueError("invalid CRT coverage")
        for draw, case in enumerate(expected):
            for packet in range(2):
                pair_ids = list(range(8)) if packet == 0 else [8]*8
                for name in ("horner", "packed") if (draw+packet) % 2 == 0 else ("packed", "horner"):
                    z = next(observations)
                    if ((z["draw"], z["packet"], z["arm"]) != (draw, packet, name) or tuple(z["fields"]) != fields
                            or z["signed_features"] != [[str(z) for z in case[i]] for i in pair_ids]
                            or len(z["field_observations"]) != len(fields)
                            or [x["plaintext_prime"] for x in z["field_observations"]] != list(fields)
                            or any(x["level"] != 0 or x["degree"] != 1 or x["checked_slots"] != SLOTS
                                   or x["wire_bytes"] <= 0 or x["online_wall_ns"] <= 0 or x["online_process_cpu_ns"] <= 0
                                   for x in z["field_observations"])
                            or len(z["serialized_bank_sha256"]) != 64):
                        raise ValueError("incomplete or mismatched encrypted packet")
                    results.append((fields, name, z))
    if next(observations, None) is not None or not results:
        raise ValueError("unexpected observation count")
    grouped = []
    for fields in sorted({x[0] for x in results}):
        for arm in ("horner", "packed"):
            rows = [z for t, name, z in results if t == fields and name == arm]
            keys = {draw: {z["serialized_bank_sha256"] for z in rows if z["draw"] == draw} for draw in (0, 1)}
            limbs = 5 if arm == "horner" else 4
            rotations = 3 if arm == "horner" else 4
            coeff_bytes = 16*SLOTS*(limbs*(limbs+1)+2*rotations)
            if (any(len(k) != 1 for k in keys.values()) or keys[0] == keys[1]
                    or len({z["serialized_bank_bytes"] for z in rows}) != 1 or rows[0]["serialized_bank_bytes"] < coeff_bytes):
                raise ValueError("wrong bank count or detached key draws")
            grouped.append({"fields": fields, "arm": arm, "unique_serialized_bank_bytes": rows[0]["serialized_bank_bytes"],
                            "coefficient_bank_bytes": coeff_bytes,
                            "sample_count": len(rows), "max_rss_bytes": max(z["process_peak_rss_bytes"] for z in rows),
                            "median_cpu_ns": median(sum(x["online_process_cpu_ns"] for x in z["field_observations"]) for z in rows),
                            "median_online_allocated_bytes": median(sum(x["online_allocated_bytes"] for x in z["field_observations"])
                                                                       for z in rows)})
    paired = []
    for draw in range(2):
        for packet in range(2):
            pair = {name: sum(f["online_process_cpu_ns"] for f in z["field_observations"])
                    for _, name, z in results if (z["draw"], z["packet"]) == (draw, packet)}
            paired.append({"draw": draw, "packet": packet,
                           "cpu_ratio": pair["packed"]/pair["horner"], "cpu_delta_ns": pair["packed"]-pair["horner"]})
    return {"schema": "mollu/b109/modular-value-replay/v1", "fixture_sha256": digest(fixture_path), "raw_sha256": digest(raw_path),
            "peak_signed_numerator_bits": peak.bit_length()+1,
            "max_sampled_feature_error": float(max(errors)), "results": grouped, "paired": paired,
            "median_paired_cpu_ratio": median(row["cpu_ratio"] for row in paired)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    fixture = commands.add_parser("fixture")
    fixture.add_argument("checkpoint", type=Path)
    fixture.add_argument("--gap-frac", type=int, required=True)
    fixture.add_argument("--value-frac", type=int, required=True)
    replay = commands.add_parser("replay")
    replay.add_argument("--fixture", type=Path, default=Path("benchmarks/batch-109-modular-value-fixture.json"))
    replay.add_argument("--raw", type=Path, default=Path("benchmarks/batch-109-modular-value-raw.json"))
    replay.add_argument("--binary", type=Path)
    replay.add_argument("--verify", type=Path)
    args = parser.parse_args()
    result = make(args.checkpoint, args.gap_frac, args.value_frac) if args.command == "fixture" else verify(args.fixture, args.raw, args.binary)
    encoded = json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n"
    if getattr(args, "verify", None):
        if args.verify.read_text() != encoded:
            raise ValueError("archived encrypted modular continuation replay differs")
        print("Batch 109 modular continuation verified")
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
