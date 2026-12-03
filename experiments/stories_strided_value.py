"""Exact preflight for multiplying received TFHE cubic phases by packed values."""

from fractions import Fraction
import json

from experiments.stories_categorical_cubic import ROOT, emit
from experiments.stories_digit_lookup import TORUS, centered, digest, torus_word
from experiments.stories_prepared_cubic import BITS, DEPTH, MODULUS


B109 = ROOT / "benchmarks/batch-109-modular-value-fixture.json"
B117 = ROOT / "benchmarks/batch-117-guarded-cubic-raw.json"
NORMALIZER = 1 << 57
GATE = Fraction(1, 2000)
RADIX = 1 << BITS


def multiply_negacyclic(left, right, modulus):
    result = [0] * len(left)
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            result[(i+j) % len(left)] += a*b if i+j < len(left) else -a*b
    return [x % modulus for x in result]


def stride_checks():
    count = 0
    for degree in (2, 4, 8, 16):
        for stride in (2, 4, 8):
            n = degree*stride
            left = [0] * n
            left[::stride] = [(-1)**i*(i*i+7) for i in range(degree)]
            right = [5-3*i for i in range(stride)] + [0] * (n-stride)
            actual = multiply_negacyclic(left, right, MODULUS)
            expected = [left[0]*v % MODULUS for v in right[:stride]]
            if actual[:stride] != expected:
                raise ValueError("strided value product changed the selected coefficient")
            count += stride
    return count


def decode(phases):
    out, prev = 0, 0
    for j, phase in enumerate(phases):
        theta = centered(phase, TORUS)
        width = min(BITS, 59-j*BITS)
        delta = (theta << width) - prev
        out += ((delta + TORUS//2) // TORUS) << (j*BITS)
        prev = theta
    return centered(out, MODULUS)


def apply_value(phases, value):
    high = (value + RADIX//2)//RADIX
    low = value - RADIX*high
    if not -RADIX//2 <= high < RADIX//2:
        raise ValueError("value does not fit the two declared digits")
    out = [low*p for p in phases]
    for j in range(1, len(out)):
        out[j] += high*phases[j-1]*(2 if j == DEPTH-1 else 1)
    return decode(out)


def exact_wide_operand_witnesses():
    # Rank-one zero-phase ciphertexts. The secret is one on 1,024 selected
    # non-prefix coordinates, with matching mask coefficients at X^(N-j).
    count = 1024
    result = []
    for bits, mode in ((31, "correlated_noise"), (34, "correlated_noise"), (35, "gadget_truncation")):
        h = 1 << bits
        a = TORUS//2 - h if mode == "correlated_noise" else h//2 - 1
        body = centered(-count*a, TORUS)
        if (body+count*a) % TORUS != 0:
            raise ValueError("counterexample requires a genuine zero-phase accumulator")
        gadget = lambda x: centered(((x+h//2)//h)*h, TORUS)//h
        phase_quotient = gadget(body) - count*gadget(-a)
        if mode == "correlated_noise":
            if phase_quotient*h % TORUS:
                raise ValueError("gadget truncation invalidates the correlated-noise witness")
            error = phase_quotient*(1 << 14)
        else:
            error = -512*phase_quotient*h
        units = Fraction(error, TORUS//RADIX)
        if units < Fraction(1, 2):
            raise ValueError("counterexample did not cross a rounding boundary")
        result.append({"smallest_gadget_scale": h, "scenario": mode, "error_torus_words": error,
                       "radix_cell_units": str(units)})
    return result


def sample(probe, case, head, arm):
    head_word = arm["output"]["expected_at_zero"]
    noisy = arm["output"]["selected_torus_phases"]
    ideal = [torus_word(head_word, BITS, j) for j in range(DEPTH)]
    if decode(noisy) != head_word or decode(ideal) != head_word:
        raise ValueError("initial selected word must satisfy Batch 117")
    old = [sum(a*gap**i << (9*(3-i)) for i, a in enumerate(row)) for row, gap in
           zip(case["coefficients"], case["gaps"], strict=True)]
    if case["gaps"][head] != probe["gap_integer"]:
        raise ValueError("value fixture and encrypted head have different gaps")
    old[head] = head_word
    peak, ideal_peak, difference = Fraction(0), Fraction(0), 0
    witness, count, misses, clean_misses = 0, 0, 0, 0
    for j, reference in enumerate(case["real_target"]):
        u = [row[j] for row in case["u"]]
        v = [row[j] for row in case["v"]]
        d = u[head] - v[head]
        ideal_numerator = sum((1 << 43)*(u[k]+v[k]) + old[k]*(u[k]-v[k]) for k in range(len(old)))
        clear = head_word*d
        encoded_clean = apply_value(ideal, d)
        observed = apply_value(noisy, d)
        if encoded_clean != centered(clear, MODULUS):
            raise ValueError("strided product control changed a noiseless phase")
        raw_delta = centered(observed - encoded_clean, MODULUS)
        live_numerator = centered(ideal_numerator + raw_delta, MODULUS)
        exact_numerator = centered(ideal_numerator, MODULUS)
        if exact_numerator != ideal_numerator:
            raise ValueError("same-width exact output does not fit the declared carrier")
        residual = abs(Fraction(live_numerator, NORMALIZER) - Fraction(reference))
        clean_residual = abs(Fraction(exact_numerator, NORMALIZER) - Fraction(reference))
        if residual > peak:
            peak, witness = residual, j
        ideal_peak = max(ideal_peak, clean_residual)
        difference = max(difference, abs(raw_delta))
        count += raw_delta != 0
        misses += residual > GATE
        clean_misses += clean_residual > GATE
    return {"peak_complete_feature_error": float(peak), "peak_exact_control_error": float(ideal_peak),
            "maximum_error_feature": witness, "peak_inherited_integer_error": difference,
            "changed_features": count, "feature_gate_misses": misses, "exact_control_misses": clean_misses}


def replay():
    model, raw = (json.loads(p.read_bytes()) for p in (B109, B117))
    if model["gap_frac"] != 9 or model["value_frac"] != 13:
        raise ValueError("wrong accuracy or fixed-point reference")
    samples = []
    for draw, cohort in zip(raw["draws"], model["cases"], strict=True):
        by_pair = {tuple(c["tokens"]): c for c in cohort}
        for probe in draw["probes"]:
            if not probe["label"].startswith("model:"):
                continue
            _, u, v, head = probe["label"].split(":")
            case = by_pair[int(u), int(v)]
            for arm, values in zip(("full", "guarded"), probe["arms"], strict=True):
                samples.append({"draw": draw["draw"], "probe": probe["label"], "arm": arm,
                                **sample(probe, case, int(head), values)})
    if len(samples) != 12:
        raise ValueError("incomplete model and phase pairs")
    return {"schema": "mollu/batch-122/strided-value/v1", "value_fixture_sha256": digest(B109),
            "gate_phases_sha256": digest(B117), "exact_stride_coefficient_checks": stride_checks(),
            "exact_zero_phase_counterexamples": exact_wide_operand_witnesses(), "observations": samples}


if __name__ == "__main__":
    emit(replay())
