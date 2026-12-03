"""Exact categorical modulus switching for the Stories cubic address."""

from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random


STATES = 5
WIDTH = STATES - 1
COARSE_MODULUS = 2048
TORUS_MODULUS = 1 << 64
STEP = TORUS_MODULUS // COARSE_MODULUS
BLOCKS = 205
PACKETS = 2048
SEED = 0xB101
METHODS = ("nearest", "mean_compensated", "adaptive_cut")
FIXTURE = "benchmarks/batch-097-interleaved-cubic-fixture.json"


def half_up(numerator, denominator):
    """Round a signed rational with positive denominator toward +∞ on ties."""
    return (2 * numerator + denominator) // (2 * denominator)


def centered_score(residuals):
    """25 times the variance in squared raw-word units, including state zero."""
    return STATES * sum(x * x for x in residuals) - sum(residuals) ** 2


def best_cut(remainders, step):
    """Compare score differences divided by step, from the all-floor lifts."""
    best = step
    difference = low = 0
    residual_sum = -sum(remainders)
    for candidate in sorted(set(remainders) - {0}, reverse=True):
        count = remainders.count(candidate)
        difference += 2 * count * (-STATES * candidate - residual_sum)
        difference += count * (STATES - count) * step
        residual_sum += count * step
        if difference < low:
            best, low = candidate, difference
    return best


def block_lifts(words, step, optimize):
    divisions = tuple(divmod(word, step) for word in words)
    cut = best_cut(tuple(r for _, r in divisions), step) if optimize else (step + 1) // 2
    return tuple(floor + int(residue >= cut) for floor, residue in divisions)


def rounding_packet(body, blocks, step):
    nearest = tuple(block_lifts(words, step, False) for words in blocks)
    adaptive = tuple(block_lifts(words, step, True) for words in blocks)
    result = {"nearest": (half_up(body, step), nearest, ())}
    for method, lifts in (("mean_compensated", nearest), ("adaptive_cut", adaptive)):
        centered = tuple(
            (0,) + tuple(k * step - x for k, x in zip(block, words, strict=True))
            for block, words in zip(lifts, blocks, strict=True)
        )
        correction = sum(sum(values) for values in centered)
        result[method] = (half_up(STATES * body - correction, STATES * step), lifts, centered)
    return result


def selected_sum(blocks, choices):
    """State zero selects the virtual zero coordinate in every block."""
    return sum(block[j - 1] for block, j in zip(blocks, choices, strict=True) if j)


def signed(value, modulus):
    return (value + modulus // 2) % modulus - modulus // 2


def check_exponent(body, blocks, step, mode, packet, choices):
    shifted_body, shifts, centered = packet
    phase = body + selected_sum(blocks, choices)
    lifted = shifted_body + selected_sum(shifts, choices)
    error = lifted * step - phase
    if mode == "nearest":
        return lifted, error
    totals = tuple(sum(residuals) for residuals in centered)
    body_error = STATES * step * shifted_body - (STATES * body - sum(totals))
    mask_error = sum(STATES * e[j] - total for e, total, j in zip(centered, totals, choices, strict=True))
    assert 2 * abs(body_error) <= STATES * step
    assert STATES * error == body_error + mask_error
    return lifted, error


def exhaustive_grid(step=8):
    strict = 0
    pointwise_regression = None
    for residues in product(range(step), repeat=WIDTH):
        cut = best_cut(residues, step)
        chosen = (0,) + tuple(step * (r >= cut) - r for r in residues)
        nearest = (0,) + tuple(step * half_up(r, step) - r for r in residues)
        alternatives = [tuple(k * step - r for k in range(-1, 3)) for r in residues]
        oracle = min(centered_score(e) for e in product(*alternatives))
        score = centered_score(chosen)
        assert score == oracle <= centered_score(nearest)
        strict += score < centered_score(nearest)
        if pointwise_regression is None and score < centered_score(nearest):
            # Exercise each possible state at every body residue for this mask.
            for body in range(step):
                packets = rounding_packet(body, (residues,), step)
                for state in range(STATES):
                    nominal = half_up(body + selected_sum((residues,), (state,)), step)
                    mean = check_exponent(body, (residues,), step, "mean_compensated",
                                          packets["mean_compensated"], (state,))[0] - nominal
                    adaptive = check_exponent(body, (residues,), step, "adaptive_cut",
                                              packets["adaptive_cut"], (state,))[0] - nominal
                    if abs(adaptive) > abs(mean):
                        pointwise_regression = {
                            "body": body, "mask_residues": residues, "state": state,
                            "mean_displacement": mean, "adaptive_displacement": adaptive,
                            "mean_variance_numerator": centered_score(nearest),
                            "adaptive_variance_numerator": score,
                        }
                        break
                if pointwise_regression is not None:
                    break
    assert pointwise_regression is not None
    return {
        "step": step,
        "residue_blocks": step ** WIDTH,
        "oracle_lifts_per_block": 4 ** WIDTH,
        "strict_improvements_over_nearest_lifts": strict,
        "pointwise_address_regression": pointwise_regression,
    }


def two_block_examples():
    masks = (
        (0, STEP // 2, STEP // 2, 2 * STEP - 1),
        (TORUS_MODULUS - 1, 3 * STEP + 1, 5 * STEP, TORUS_MODULUS - STEP // 2),
    )
    half_tie_masks = ((STEP // 2,) * WIDTH,) * 2
    examples = []
    fixtures = [(body, masks) for body in (0, STEP - 1, TORUS_MODULUS - 1)]
    fixtures.append((0, half_tie_masks))
    for body, masks in fixtures:
        packets = rounding_packet(body, masks, STEP)
        outputs = {}
        for mode, packet in packets.items():
            switched_body, lifts, _ = packet
            wire_body = switched_body % COARSE_MODULUS
            wire_masks = tuple(tuple(k % COARSE_MODULUS for k in block) for block in lifts)
            errors = []
            for choices in product(range(STATES), repeat=len(masks)):
                exponent, error = check_exponent(body, masks, STEP, mode, packet, choices)
                assert exponent % COARSE_MODULUS == (wire_body + selected_sum(wire_masks, choices)) % COARSE_MODULUS
                assert signed(error, TORUS_MODULUS) == error
                errors.append(str(error))
            outputs[mode] = {"body": wire_body, "masks": wire_masks, "phase_error_raw_words": errors}
        examples.append({"body_raw_word": str(body), "mask_raw_words": [[str(x) for x in row] for row in masks],
                         "states_checked": STATES ** len(masks), "outputs": outputs})
    return examples


def simulated_cohort(probes):
    rng = Random(SEED)
    histograms = {method: Counter() for method in METHODS}
    squared = dict.fromkeys(METHODS, 0)
    conditional = dict.fromkeys(METHODS[1:], 0)
    misses = Counter()
    paired = Counter()
    for index in range(PACKETS):
        gap = probes[index % len(probes)]["gap_word"]
        clear = (gap << 18) - STEP // 2
        nominal = half_up(clear, STEP)
        assert nominal == gap >> 35
        masks = tuple(tuple(rng.getrandbits(64) for _ in range(WIDTH)) for _ in range(BLOCKS))
        states = tuple(rng.randrange(STATES) for _ in range(BLOCKS))
        body = (clear - selected_sum(masks, states)) % TORUS_MODULUS
        packets = rounding_packet(body, masks, STEP)
        current = {}
        for method, packet in packets.items():
            lifted, error = check_exponent(body, masks, STEP, method, packet, states)
            displacement = signed(lifted - nominal, COARSE_MODULUS)
            histograms[method][displacement] += 1
            squared[method] += error * error
            current[method] = displacement
            misses[method] += abs(displacement) > 10
            if method != "nearest":
                conditional[method] += sum(centered_score(e) for e in packet[2])
        for control, treatment in zip(METHODS, METHODS[1:]):
            prefix = f"{control}_to_{treatment}"
            left, right = map(abs, (current[control], current[treatment]))
            paired[prefix + "_improved"] += right < left
            paired[prefix + "_same"] += right == left
            paired[prefix + "_worse"] += right > left
            paired[prefix + "_miss_resolved"] += left > 10 >= right
            paired[prefix + "_miss_introduced"] += right > 10 >= left
    return {
        "source_modulus": str(TORUS_MODULUS), "coarse_modulus": COARSE_MODULUS,
        "blocks": BLOCKS, "states_per_block": STATES, "packets": PACKETS, "seed": SEED,
        "raw_phase_squared_error_denominator": str(PACKETS * STEP ** 2),
        "conditional_mask_variance_denominator": str(PACKETS * STATES ** 2 * STEP ** 2),
        "arms": {
            method: {
                "coarse_displacement_histogram": dict(sorted(histograms[method].items())),
                "worst_absolute_displacement": max(map(abs, histograms[method])),
                "ten_step_misses": misses[method],
                "raw_phase_squared_error_sum": str(squared[method]),
                "raw_phase_mean_squared_error": float(Fraction(squared[method], PACKETS * STEP ** 2)),
            } for method in METHODS
        },
        "conditional_mask_variance_numerators": {key: str(value) for key, value in conditional.items()},
        "adaptive_to_mean_conditional_mask_variance": str(Fraction(conditional["adaptive_cut"],
                                                                    conditional["mean_compensated"])),
        "paired_counts": dict(paired),
    }


def report(fixture):
    raw = fixture.read_bytes()
    data = json.loads(raw)
    if data["schema"] != "mollu/batch-097/fixture/v1" or len(data["probes"]) != 54:
        raise ValueError("Expected the pinned 54-gap cubic fixture")
    return {
        "schema": "mollu/batch-101/categorical-rounding/v1",
        "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "fixture_sha256": sha256(raw).hexdigest(),
        "exhaustive_lift_oracle": exhaustive_grid(),
        "two_block_full_word_examples": two_block_examples(),
        "simulated_zero_input_noise": simulated_cohort(data["probes"]),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=Path(FIXTURE))
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    encoded = json.dumps(report(args.fixture), sort_keys=True, indent=2, allow_nan=False) + "\n"
    if args.verify is None:
        print(encoded, end="")
    elif args.verify.read_text() != encoded:
        raise ValueError("archived exact categorical rounding report disagrees with replay")
    else:
        print("Batch 101 exact categorical rounding verified")


if __name__ == "__main__":
    main()
