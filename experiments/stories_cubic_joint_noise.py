"""Screen cubic torus lane errors against the full projected checkpoint."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import ceil, factorial
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BENCHMARKS = ROOT / "benchmarks"
INPUTS = {
    "b089": BENCHMARKS / "batch-089-two-token-lut.json",
    "fixture": BENCHMARKS / "batch-097-interleaved-cubic-fixture.json",
    "raw": BENCHMARKS / "batch-097-interleaved-cubic-raw.json",
    "b098": BENCHMARKS / "batch-098-cubic-address-envelope.json",
}
GAP_SCALE = 1 << 40
TORUS = 1 << 64
UPWARD_GRID = 1 << 36
MAX_DISPLACEMENT = 10
LOCAL_RADIUS = Fraction(MAX_DISPLACEMENT + 4, 32)
FEATURE_GATE = Fraction(1, 2000)
PROFILES = ((1024, 2), (1024, 3), (4096, 2), (4096, 3))


def read_inputs():
    contents = {name: path.read_bytes() for name, path in INPUTS.items()}
    fingerprints = {name: sha256(data).hexdigest() for name, data in contents.items()}
    inputs = {name: json.loads(data) for name, data in contents.items()}
    b089, fixture, raw, b098 = (inputs[name] for name in INPUTS)
    if (b089["schema"] != "mollu/batch-089/two-token-lut/v1"
            or fixture["schema"] != "mollu/batch-097/fixture/v1"
            or raw["schema"] != "mollu/batch-097/direct-cubic/v1"
            or b098["schema"] != "mollu/batch-098/address-envelope/v1"
            or fixture["b089_sha256"] != fingerprints["b089"]
            or raw["fixture_sha256"] != fingerprints["fixture"]
            or [b098[name + "_sha256"] for name in ("b089", "fixture", "raw")]
            != [fingerprints[name] for name in ("b089", "fixture", "raw")]):
        raise ValueError("source receipts are incompatible")
    return inputs, fingerprints


def exact_clear_budget(evidence):
    derivative = Fraction(evidence["sigmoid_fourth_derivative"])
    nodal_product = max(abs((z - Fraction(1, 64)) * (z - Fraction(9, 64)))
                        for z in (Fraction(0), Fraction(5, 64), LOCAL_RADIUS ** 2))
    interpolation = derivative * nodal_product / factorial(4)
    rounding = sum(LOCAL_RADIUS ** k for k in range(4)) / (1 << 18)
    min_tail = 12 + Fraction(1, 8) - LOCAL_RADIUS
    tail_error = 1 / sum(min_tail ** k / factorial(k) for k in range(65))
    upstream = Fraction(evidence["upstream_gap_error"])
    sensitivity = Fraction(evidence["head_sensitivity"])
    clear = (max(interpolation + rounding, tail_error) + upstream / 4) * sensitivity
    if not 0 < clear < FEATURE_GATE:
        raise ValueError("no remaining feature margin under the declared enclosure")
    return {
        "fourth_derivative": derivative,
        "local_radius": LOCAL_RADIUS,
        "nodal_product": nodal_product,
        "interpolation": interpolation,
        "compensated_rounding": rounding,
        "clipped_tail": tail_error,
        "upstream_gap_error": upstream,
        "head_sensitivity": sensitivity,
        "clear_feature_error": clear,
        "feature_margin": FEATURE_GATE - clear,
    }


def observed_lane_caps(fixture, raw):
    origin, scale, shifts, table = (fixture[key] for key in
                                    ("signed_origin", "coefficient_scale", "torus_shifts", "table"))
    if (origin, scale, len(shifts), len(table)) != (-77, 1 << 17, 4, 155) or table[127] != [scale // 2, 0, 0, 0]:
        raise ValueError("invalid fixed-point table or newly reachable signed bin −78")
    if any(abs(word << shift) > TORUS // 4
           for row in table for word, shift in zip(row, shifts, strict=True)):
        raise ValueError("the table no longer reserves the quarter-turn decoding guard")
    gains = [Fraction(1 << (64 - shift), scale) for shift in shifts]
    if gains != list(map(Fraction, fixture["torus_noise"]["decoded_torus_coefficient_gains"])):
        raise ValueError("mismatched torus decoding units")
    caps = {f"{n}-{digits}": [0] * 4 for n, digits in PROFILES}
    expected = {(draw, n, digits) for draw in (0, 1) for n, digits in PROFILES}
    paired = {}
    max_displacements = {}
    for arm in raw["arms"]:
        draw, n, digits = (arm[key] for key in ("draw", "degree", "digits"))
        expected.remove((draw, n, digits))
        inputs = []
        maxima = caps[f"{n}-{digits}"]
        for probe, observation in zip(fixture["probes"], arm["observations"], strict=True):
            if probe["label"] != observation["label"]:
                raise ValueError("mismatched recorded input")
            gap_word = probe["gap_word"]
            address = observation["coarse_address"]
            displacement = abs(address - gap_word // (1 << 35))
            if abs(gap_word) > 19 * GAP_SCALE or displacement > MAX_DISPLACEMENT:
                raise ValueError("archived probe escapes the declared address event")
            max_displacements[draw] = max(displacement, max_displacements.get(draw, 0))
            index = address // 8
            expected_words = [-scale // 2, 0, 0, 0] if index == -78 else table[index - origin]
            if expected_words != observation["table_words"]:
                raise ValueError("recorded lookup words disagree with the signed table")
            inputs.append((observation["input_sha256"], observation["input_noise"], address))
            for lane, (word, phase, shift) in enumerate(zip(expected_words, observation["sample_phases"], shifts, strict=True)):
                if not isinstance(phase, int) or not -TORUS // 2 <= phase < TORUS // 2:
                    raise ValueError("phase is not a signed torus word")
                residual = abs(phase - (word << shift))
                if residual >= TORUS // 4:
                    raise ValueError("sampled error cannot be used with the frozen decoding guard")
                maxima[lane] = max(maxima[lane], residual)
        if paired.setdefault(draw, inputs) != inputs:
            raise ValueError("arm lost packet or address pairing")
    if expected:
        raise ValueError("missing encrypted profile")
    future_caps = [ceil(Fraction(5 * cap, 4)) for cap in caps["1024-2"]]
    cases = {"unit_common_gain": [TORUS] * 4, **caps, "future_1024-2": future_caps}
    return cases, gains, max_displacements


def witness_value(witness, lane_caps, gains):
    total = Fraction(0)
    for gap_word, left, right in zip(witness["gap_words"], witness["projected_previous_f64_hex"],
                                     witness["projected_current_f64_hex"], strict=True):
        left_value, right_value = (Fraction(float.fromhex(text)) for text in (left, right))
        gap = Fraction(abs(gap_word), GAP_SCALE)
        head = sum(Fraction(cap, TORUS) * gain * gap**k
                   for k, (cap, gain) in enumerate(zip(lane_caps, gains, strict=True)))
        total += abs(left_value - right_value) * head
    return total


def projected_sweep(checkpoint, b089, cases, gains):
    import numpy as np

    from experiments.stories_two_token_lut import exact_logit
    from experiments.stories_two_token_rank import model

    raw = checkpoint.read_bytes()
    if sha256(raw).hexdigest() != b089["model_hash"]:
        raise ValueError("unexpected pinned checkpoint")
    _, wo, values, _, gaps = model(raw)
    exact, fixed_logit = exact_logit(raw, gaps, b089["counterfactual_raw_cap_comparison"]["hypothetical_q_for_native"][0])
    if fixed_logit["word_sha256_i64le"] != b089["exact_logit"]["word_sha256_i64le"]:
        raise ValueError("incorrect fixed-point logit recipe")
    projected = np.einsum("huc,whc->huw", values, wo.reshape(64, 8, 8))
    scores = np.abs(exact)
    if exact.shape != (8, 512, 512) or projected.shape != (8, 512, 64):
        raise ValueError("incorrect projection shape")

    def outward(value):
        return np.nextafter(value, np.inf)

    results = {}
    for name, lane_caps in cases.items():
        decoded_caps = [outward(float(Fraction(cap, TORUS) * gain))
                        for cap, gain in zip(lane_caps, gains, strict=True)]
        amplification = np.full_like(scores, decoded_caps[-1])
        for cap in reversed(decoded_caps[:-1]):
            amplification = outward(outward(amplification * scores) + cap)
        upper, position = 0.0, None
        for start in range(0, 512, 16):
            end = start + 16
            envelope = np.zeros((end - start, 512, 64))
            for h in range(8):
                difference = projected[h, start:end, None, :] - projected[h, None, :, :]
                weight = outward(np.abs(difference))
                term = outward(weight * amplification[h, start:end, :, None])
                envelope = outward(envelope + term)
            offset = int(np.argmax(envelope))
            block_upper = float(envelope.flat[offset])
            if block_upper > upper:
                upper = block_upper
                u, v, feature = map(int, np.unravel_index(offset, envelope.shape))
                position = (start + u, v, feature)
        if position is None or not np.isfinite(upper):
            raise ValueError("nonfinite or empty projection scan")
        u, v, feature = position
        witness = {
            "coordinate": list(position),
            "gap_words": [int(gap * GAP_SCALE) for gap in exact[:, u, v]],
            "projected_previous_f64_hex": [float(weight).hex() for weight in projected[:, u, feature]],
            "projected_current_f64_hex": [float(weight).hex() for weight in projected[:, v, feature]],
        }
        results[name] = {
            "upper_dyadic_units": ceil(Fraction(upper) * UPWARD_GRID),
            "witness": witness,
        }
    return results


def acceptance(results, caps, gains, budget):
    if set(results) != set(caps):
        raise ValueError("missing projected lane budget")
    classification = {}
    for name, values in results.items():
        witness = values["witness"]
        u, v, feature = witness["coordinate"]
        if (not 0 <= u < 512 or not 0 <= v < 512 or not 0 <= feature < 64
                or len(witness["gap_words"]) != 8 or any(abs(gap) > 19 * GAP_SCALE for gap in witness["gap_words"])):
            raise ValueError("witness leaves the declared model")
        exact = witness_value(witness, caps[name], gains)
        padded = Fraction(values["upper_dyadic_units"], UPWARD_GRID)
        if not 0 <= padded - exact <= Fraction(2, UPWARD_GRID):
            raise ValueError("rounded upper bound does not enclose its declared maximizing witness")
        total = padded + budget["clear_feature_error"]
        classification[name] = {
            "exact_witness_projection": str(exact),
            "projected_upper": float(padded),
            "combined_upper": float(total),
            "passes_conditional_gate": name != "unit_common_gain" and total <= FEATURE_GATE,
        }
    return classification


def receipt(projected, inputs, fingerprints):
    caps, gains, maxima = observed_lane_caps(inputs["fixture"], inputs["raw"])
    budget = exact_clear_budget(inputs["b098"]["exact_budget"])
    return {
        "schema": "mollu/batch-099/cubic-joint-noise/v1",
        "inputs_sha256": fingerprints,
        "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "exponent_displacement_budget": MAX_DISPLACEMENT,
        "maximum_archived_displacement_by_draw": list(maxima[draw] for draw in range(2)),
        "exact_clear_budget": {key: str(value) for key, value in budget.items()},
        "lane_caps_torus_words": caps,
        "projected_results": projected,
        "upward_projection_grid": UPWARD_GRID,
        "conditional_decisions": acceptance(projected, caps, gains, budget),
        "finite_pairs": 512**2,
        "features": 64,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.checkpoint is None and args.verify is None:
        parser.error("supply the pinned checkpoint for a full scan or a receipt to verify")
    inputs, fingerprints = read_inputs()
    archive = json.loads(args.verify.read_bytes()) if args.verify else None
    if args.checkpoint:
        cases, gains, _ = observed_lane_caps(inputs["fixture"], inputs["raw"])
        projected = projected_sweep(args.checkpoint, inputs["b089"], cases, gains)
    else:
        projected = archive["projected_results"]
    report = receipt(projected, inputs, fingerprints)
    if args.verify:
        if report != archive:
            raise ValueError("archived cubic noise screen differs from replay")
        mode = "full finite scan" if args.checkpoint else "exact witness and budget"
        print(f"Batch 099 {mode} verified")
    else:
        print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
