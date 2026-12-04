"""Exact range, prime and packet screen for ordinary BGV paired rows."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import gcd, isqrt
from pathlib import Path

from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.projected_trace_storage_screen import prime64
from experiments.stories_b219_small_field_receiver import fixture_bytes
from experiments.stories_b248_quadratic_prepared import Codec, product_exact


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/266-bgv-row-pair-spec.md"
B170 = ROOT / "benchmarks/batch-170-residual-rms-fixture.json"
B263 = ROOT / "benchmarks/batch-263-paired-head-raw.json"
ARCHIVE = ROOT / "benchmarks/batch-266-bgv-row-pair.json"
BITS = 96
RESIDUAL_DENOM = 1 << BITS
ENERGY_DENOM = 3125 * RESIDUAL_DENOM  # 64 epsilon = 2/3125, before the chart's division by 7.
GATE = Fraction(1, 2000)


def nearest_even(word, discarded):
    if discarded <= 0:
        return word << -discarded
    base = 1 << discarded
    q, r = divmod(word, base)
    return q + int(2 * r > base or (2 * r == base and q % 2))


def exact_integer(value):
    require(value.denominator == 1, "dyadic reference exceeds exact common denominator")
    return value.numerator


def fixture():
    data, b170 = fixture_bytes(), strict_json(B170.read_bytes())
    require(sha256(data).hexdigest() == "17729e06b0fc164037f0d033f07269fa5da5287dc998b679e1f3f917b68b8dc0",
            "B219 prepared fixture changed")
    rows = []
    for row, model in zip(strict_json(data)["rows"], b170["pairs"], strict=True):
        require(row["tokens"] == model["tokens"] and row["skip_target"] == model["skip"], "fixture pairing")
        gains = [(h << 16) + l for h, l in zip(*row["gain"], strict=True)]
        ds = row["differences"]
        offset = [m + (s << 17) for m, s in zip(row["mean"], row["skip_f13"], strict=True)]
        prepared_words = [sum(g * d for g, d in zip(gains, features, strict=True)) + (o << 16)
                          for features, o in zip(ds, offset, strict=True)]
        reference = [(p << (BITS - 46), exact_integer(RESIDUAL_DENOM * (Fraction(v) + Fraction(s))))
                     for p, v, s in zip(prepared_words, row["projection_target"], model["skip"], strict=True)]
        model_energy = Fraction(model["model_energy"])
        rebuilt = Fraction(sum(x[1] ** 2 for x in reference), 64 * RESIDUAL_DENOM**2) + Fraction(1, 100000)
        require(abs(rebuilt - model_energy) <= model_energy * Fraction(256, 1 << 52), "B170 model energy pairing")
        energies = (sum(p * p for p in prepared_words) * (ENERGY_DENOM >> 92) + 2 * RESIDUAL_DENOM,
                    exact_integer(64 * ENERGY_DENOM * model_energy))
        rows.append((row["tokens"], gains, ds, offset, reference, energies))
    require(len(rows) == 32 and all(len(row[2]) == 64 for row in rows), "complete 32 by 64 fixture")
    return rows


def quantized(rows, fg, fd, clip_g, clip_d, share_offset):
    def convert(value, bits, cap):
        return nearest_even(max(-cap, min(value, cap)) if cap is not None else value, bits)

    for _, g, ds, off, _, _ in rows:
        gains = [convert(x, 33 - fg, 1 << 31 if clip_g else None) for x in g]
        differences = [[convert(x, 13 - fd, 1 << 12 if clip_d else None) for x in feature] for feature in ds]
        offsets = [nearest_even(o, 30 - fg - fd + (3 if share_offset else 0)) for o in off]
        yield gains, differences, offsets


def profile(rows, fg, fd, clip_g, clip_d, share, payload):
    bits = fg + fd
    # Use common integer units for every comparison, including the exact model gate.
    er, witnesses = [0] * 4, [None] * 4
    extremes_r, energies = [None, None], []
    chart = True

    def record(i, err, at):
        if err > er[i]:
            er[i], witnesses[i] = err, at

    for (tokens, _, _, _, refs, energy_refs), (gains, ds, offsets) in zip(rows, payload, strict=True):
        res = [sum(a * b for a, b in zip(gains, d, strict=True)) + (8 if share else 1) * off
               for d, off in zip(ds, offsets, strict=True)]
        lo, hi = min(res), max(res)
        extremes_r = [lo if extremes_r[0] is None else min(lo, extremes_r[0]),
                      hi if extremes_r[1] is None else max(hi, extremes_r[1])]
        for f, (r, ref) in enumerate(zip(res, refs, strict=True)):
            for k in range(2):
                record(k, abs((r << (BITS - bits)) - ref[k]), [tokens, f, r])
        sq = sum(r * r for r in res)
        energies.append(sq)
        unit_sq = sq * (ENERGY_DENOM >> (2 * bits)) + 2 * RESIDUAL_DENOM
        chart &= 2 * ENERGY_DENOM < unit_sq < 16 * ENERGY_DENOM
        for k in range(2):
            record(k + 2, abs(unit_sq - energy_refs[k]), [tokens, sq])
    valid = chart and all(e * GATE.denominator <= den for e, den in
                          zip(er, [RESIDUAL_DENOM] * 2 + [7 * ENERGY_DENOM] * 2, strict=True))
    signature = [fg, fd, clip_g, clip_d, share]
    peak = max(abs(e - 9 * (1 << (2 * bits))) for e in energies)
    step = gcd(*(e - energies[0] for e in energies)) or 1
    span = max(energies) - min(energies)
    width = 2 * max(peak, -extremes_r[0], extremes_r[1]) + 1
    efficient = max(span // step, 2 * max(map(abs, extremes_r))) + 1
    return {"spec": signature, "fraction_bits": bits, "passed": valid, "strict_chart": chart,
            "errors": [str(Fraction(e, den)) for e, den in zip(er,
                       [RESIDUAL_DENOM] * 2 + [7 * ENERGY_DENOM] * 2, strict=True)],
            "error_witnesses": witnesses, "residual_extrema": extremes_r, "energy_squares_extrema": [min(energies), max(energies)],
            "centered_energy_peak": peak, "energy_common_exact_divisor": step, "signed_width": width,
            "public_interval_divided_width": efficient}


def prime_at(floor, period, ceiling=(1 << 61) - 1):
    for candidate in range(floor + (1 - floor) % period, ceiling + 1, period):
        if prime64(candidate):
            return candidate
    return None


def largest_primes(bits, period, excluded):
    ceiling = (1 << bits) - 1
    found = []
    for x in range(ceiling - (ceiling - 1) % period, (1 << (bits - 1)) - 1, -period):
        if x not in excluded and prime64(x):
            found.append(x)
            if len(found) == 2:
                break
    return found


def split_pair(width, period):
    hi = prime_at(isqrt(width - 1) + 1, period)
    while hi is not None:
        for lo in range(hi - period, 1, -period):
            if lo * hi < width:
                break
            if prime64(lo):
                return [lo, hi]
        hi = prime_at(hi + 1, period)
    raise RuntimeError("no allowed split pair")


def key_words(n, high_keys, low_keys, high_bits, low_bits, p_bits):
    return n * (high_keys * 2 * (high_bits + p_bits) + low_keys * (low_bits + p_bits)) // 8


def geometry(n, fields):
    t = max(fields)
    p = prime_at(2, 2 * n)
    while p in fields:
        p = prime_at(p + 1, 2 * n)
    q_floor = 1 + 2 * (isqrt(78 * t**4 * n * 16**2 - 1) + 1)
    high_frames = 4 * 4096 // n * 2 + 2  # All gain/difference frames, offset and residual.
    high_keys, low_keys = 2 + int(n == 8192), 4  # Relin and row exchange, possibly panel fold.
    raw_recur = len(fields) * n * 8 * (4 * high_frames + 2)
    raw_keys = n * 8 * (high_keys * 6 + low_keys * 2)
    raw = {"native_recurrent_coefficient_bytes": raw_recur, "native_seeded_key_coefficient_bytes": raw_keys,
           "native_first_coefficient_bytes": raw_recur + raw_keys}
    pools = {b: largest_primes(b, 2 * n, {*fields, p}) for b in range(n.bit_length(), 62)}
    candidates = []
    for b0, qs in pools.items():
        for b1, ds in pools.items():
            for q0 in qs:
                for d in ds:
                    if q0 > t and q0 != d and q0 * d >= q_floor:
                        tight = len(fields) * 2 * n * (high_frames * (b0 + b1) + b0) // 8
                        keys = key_words(n, high_keys, low_keys, b0 + b1, b0, p.bit_length())
                        candidates.append((tight, tight + keys, q0 * d, q0, d))
    if not candidates:
        return {**raw, "fields": fields, "p": p, "first_tensor_model_q_floor": q_floor,
                "admissible_geometry": False}
    tight, first, _, q0, d = min(candidates)
    require(all(x % (2 * n) == 1 and prime64(x) for x in [q0, d, p, *fields])
            and len({q0, d, p, *fields}) == 3 + len(fields), "exact admissible Q/P/t primes")
    return {**raw, "fields": fields, "q": [q0, d], "p": p, "first_tensor_model_q_floor": q_floor,
            "admissible_geometry": True, "modeled_recurrent_tight_coefficient_bytes": tight,
            "modeled_first_tight_coefficient_bytes": first}


def ckks_wire():
    obj = strict_json(B263.read_bytes())
    require(obj["passed_all_profiles"] and obj["ring_degree"] == 4096 and obj["public_key_bytes"] == 0,
            "binding strongest compact CKKS control")
    accumulated = {}
    for name, draws in obj["draws"].items():
        amounts = set()
        for draw in draws:
            require(draw["passed"] and len(draw["request"]) == 9, "qualified compact control")
            frames = [*draw["request"], draw["residual"]["frame"], draw["energy"]["frame"]]
            keys = [row["seeded_wire"] for row in draw["evaluation_keys"]]
            amounts.add(tuple(sum(frame[k] for frame in items) for k in
                              ("native_bytes", "native_coefficient_bytes", "tight_coefficient_bytes")
                              for items in (frames, keys)))
        require(len(amounts) == 1, "both realized compact draws agree")
        a = next(iter(amounts))
        labels = ("observed_native_recurrent_bytes", "observed_native_seeded_key_bytes",
                  "native_recurrent_coefficient_bytes", "native_seeded_key_coefficient_bytes",
                  "modeled_recurrent_tight_coefficient_bytes", "modeled_tight_seeded_key_coefficient_bytes")
        accumulated[name] = dict(zip(labels, a, strict=True))
    return accumulated


def center(value, modulus):
    return (value + modulus // 2) % modulus - modulus // 2


def fold(poly, exponent):
    result = poly.copy()
    for i, value in enumerate(poly):
        wraps, j = divmod(i * exponent, len(poly))
        result[j] += -value if wraps % 2 else value
    return result


def feature_fold(poly):
    for steps in (32, 64, 128, 256, 512, 1024):
        poly = fold(poly, pow(5, steps, 2 * len(poly)))
    return poly


def canonical_late_drop(square, n, t, q, d, targets, read):
    # A coefficient-ring fixture with canonical centered input and zero masks.
    # This grants the public chart offset at readout and isolates the nonlinear phase.
    tinv = pow(t, -1, q * d)
    highs = [x * tinv % (q * d) for x in square]
    quotients = [(x - center(x % d, d)) // d for x in highs]
    phase = feature_fold([t * x for x in quotients])
    wrapped = [center(x, q) for x in phase]
    quotient_phase = [(x - t * center(h % d, d)) // d for x, h in zip(square, highs, strict=True)]
    require(all((a - b) % q == 0 for a, b in zip(quotient_phase, [t * x for x in quotients], strict=True)),
            "native coefficient quotient congruence")
    clean_fold = feature_fold(quotient_phase)
    values = [x * d % t for x in read(wrapped)]
    expected = [targets[i % 32] % t for i in range(n)]
    wrong = [i for i, (a, b) in enumerate(zip(values, expected, strict=True)) if a != b]
    return {"wrong_physical_slots": len(wrong),
            "wrapped_clean_accumulator_coordinates": sum(x != y for x, y in zip(clean_fold, wrapped, strict=True)),
            "first_wrong": [wrong[0], values[wrong[0]], expected[wrong[0]]] if wrong else None,
            "output_scale_mod_t": pow(d, -1, t), "normalized_clean_peak": max(map(abs, clean_fold))}


def check_layout(rows, n, case, geometry, use_interval):
    values = list(quantized(rows, *case["spec"]))
    share = case["spec"][-1]
    residual = [[sum(a * b for a, b in zip(g, feature, strict=True)) + (8 if share else 1) * m
                 for feature, m in zip(ds, ms, strict=True)] for g, ds, ms in values]
    energies = [sum(x * x for x in row) for row in residual]
    anchor = min(energies) if use_interval else 9 << (2 * case["fraction_bits"])
    divisor = case["energy_common_exact_divisor"] if use_interval else 1
    require(all((x - anchor) % divisor == 0 for x in energies), "energy scalar division is exact")
    quotients = [(x - anchor) // divisor for x in energies]
    panels, shards = n // 4096, 4 * 4096 // n
    order = [(s * pow(5, j, 2 * n) % (2 * n) - 1) // 2 for s in (1, -1) for j in range(n // 2)]
    require(len(set(order)) == n, "both root rows are covered")
    residue_rows, energy_rows, records = [], [], []
    for t in geometry["fields"]:
        codec = Codec(n, t, 1)

        def put(words):
            arranged = [(0, 0)] * n
            for i, x in zip(order, words, strict=True):
                arranged[i] = (x, 0)
            return codec.encode(arranged)

        def read(poly):
            ordered = codec.evaluate(poly)
            return [ordered[i][0] for i in order]

        target_r = [r for f in range(64) for r in (residual[q][f] for q in range(32))] * (2 * panels)
        offset = [values[q][2][f] for f in range(64) for q in range(32)] * (2 * panels)
        accum = [0] * n
        for j in range(shards):
            g, d = [], []
            for row in range(2):
                for h in range(panels):
                    h_ix = 4 * row + panels * j + h
                    for f in range(64):
                        for q in range(32):
                            g.append(values[q][0][h_ix])
                            d.append(values[q][1][f][h_ix])
            tensor = product_exact(put(g), put(d), [0] * n)
            require(read(tensor) == [a * b % t for a, b in zip(g, d, strict=True)], "ordinary two-row tensor")
            accum = [a + b for a, b in zip(accum, tensor, strict=True)]
        if share:
            accum = [a + shards * b for a, b in zip(accum, put(offset), strict=True)]
        if panels == 2:
            accum = fold(accum, pow(5, 2048, 2 * n))
        accum = fold(accum, 2 * n - 1)
        if not share:
            accum = [a + b for a, b in zip(accum, put(offset), strict=True)]
        actual_r = read(accum)
        require(actual_r == [x % t for x in target_r], "residual in every physical root slot")
        square = product_exact([center(x, t) for x in accum], [center(x, t) for x in accum], [0] * n)
        e = read(feature_fold(square))
        modular_e = [(x - anchor) * pow(divisor, -1, t) % t for x in e]
        require(modular_e == [quotients[i % 32] % t for i in range(n)], "energy in every physical root slot")
        residue_rows.append(actual_r[:2048])
        energy_rows.append(modular_e[:32])
        item = {"field": t, "verified_residual_slots": n, "verified_energy_slots": n}
        if geometry["admissible_geometry"]:
            item["canonical_clean_late_drop"] = canonical_late_drop(square, n, t, *geometry["q"], energies, read)
        records.append(item)

    modulus = 1
    for t in geometry["fields"]:
        modulus *= t
    multipliers = [(modulus // t) * pow(modulus // t, -1, t) for t in geometry["fields"]]

    def crt(columns, signed):
        words = [sum(x * a for x, a in zip(col, multipliers, strict=True)) % modulus
                 for col in zip(*columns, strict=True)]
        return [center(x, modulus) for x in words] if signed else words

    require(crt(residue_rows, True) == target_r[:2048] and crt(energy_rows, not use_interval) == quotients,
            "signed residual and exact independent energy decoding")
    return {"per_field": records, "verified_residual_values": 2048, "verified_energy_values": 32,
            "energy_anchor": anchor, "energy_exact_divisor": divisor}


def result():
    rows = fixture()
    roster = {}
    best = []
    all_cases_hash = sha256()
    for cg, cd, share in ((g, d, s) for g in (False, True) for d in (False, True) for s in (False, True)):
        cases = []
        for fg in range(34):
            for fd in range(14):
                case = profile(rows, fg, fd, cg, cd, share, quantized(rows, fg, fd, cg, cd, share))
                all_cases_hash.update(json.dumps(case, sort_keys=True, separators=(",", ":")).encode())
                cases.append(case)
        eligible = [case for case in cases if case["passed"]]
        name = f"gain_clip={int(cg)},difference_clip={int(cd)},shared_offset={int(share)}"
        roster[name] = {"case_count": len(cases), "eligible_count": len(eligible),
                        "minimum_fraction_bits": min((c["fraction_bits"] for c in eligible), default=None)}
        if eligible:
            best.extend(eligible)
        else:
            roster[name]["least_worst_failure"] = min(cases, key=lambda c:
                (max(Fraction(e) for e in c["errors"]), c["spec"]))
    require(best, "no exact factor candidate")
    candidates = {policy: min(best, key=lambda c: (c[key], c["spec"])) for policy, key in
                  (("canonical_signed", "signed_width"), ("public_interval_divided", "public_interval_divided_width"))}
    geometries, layouts = {}, {}
    for n in (4096, 8192):
        geometries[str(n)], layouts[str(n)] = {}, {}
        for policy, case in candidates.items():
            signed = policy == "canonical_signed"
            width = case["signed_width" if signed else "public_interval_divided_width"]
            geometries[str(n)][policy] = {
                "single": geometry(n, [prime_at(width, 2 * n)]),
                "split": geometry(n, split_pair(width, 2 * n)),
            }
            layouts[str(n)][policy] = {name: check_layout(rows, n, case, geom, not signed)
                                       for name, geom in geometries[str(n)][policy].items()}
    ymin, ymax = min(r[-1][1] for r in rows), max(r[-1][1] for r in rows)
    physical_span = Fraction(ymax - ymin, 7 * ENERGY_DENOM)
    f = min(c["fraction_bits"] for c in best)
    same_unit_span = (physical_span - 2 * GATE) * 7 * (1 << (2 * f))
    interval_min = 1 + (same_unit_span.numerator + same_unit_span.denominator - 1) // same_unit_span.denominator
    return {"schema": "mollu-b266-exact-bgv-row-pair/v1", "b170_sha256": file_sha256(B170),
            "b263_sha256": file_sha256(B263), "spec_sha256": file_sha256(SPEC),
            "source_sha256": file_sha256(Path(__file__)), "quantizer_catalog_sha256": all_cases_hash.hexdigest(),
            "quantizer_cases": roster, "selected_exact_words": candidates, "prime_geometry": geometries,
            "exact_ring_layout_and_clean_drop": layouts,
            "measured_b263_frames_and_keys": ckks_wire(),
            "minimum_eligible_fraction_bits": f, "model_chart_span": str(physical_span),
            "min_field_width_for_any_passing_saturation_in_same_unit_without_exact_division": interval_min}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    output = json.dumps(result(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(output == ARCHIVE.read_text(), "B266 exact replay differs")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
