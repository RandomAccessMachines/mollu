"""Integer certificates for Batch 044's terminal coefficient precision."""

import json
from hashlib import sha256
from math import isqrt, prod

from experiments import coefficient_digits as layout
from experiments.joint_score_basis import joint_basis


DEGREE, STRIDE, FRESH_ERROR = 4096, 5, 19
BGV_Q = (576460752303415297, 1152921504606830593)
CKKS_Q = (17179926529, 17179967489)
NARROWER_BALANCED_CKKS_Q = (8589852673, 17179926529)
SINGLE_LIMB_LIMIT = 1 << 61


def ring_product(left, right):
    """Multiply canonical sparse polynomials in the integer negacyclic ring."""
    coefficients = [0] * DEGREE
    for i, a in left.items():
        for j, b in right.items():
            k = i + j
            if k < DEGREE:
                coefficients[k] += a * b
            else:
                coefficients[k - DEGREE] -= a * b
    return {i: a for i, a in enumerate(coefficients) if a}


def l1(poly):
    return sum(map(abs, poly.values()))


def spectral_bound(poly):
    """Return an integer upper bound on the largest negacyclic root magnitude."""
    adjoint = {}
    for i, value in poly.items():
        index, sign = layout.signed_monomial(-i, DEGREE)
        adjoint[index] = sign * value
    squared_magnitude = ring_product(poly, adjoint)
    fourth_power_l1 = l1(ring_product(squared_magnitude, squared_magnitude))
    floor_fourth_root = isqrt(isqrt(fourth_power_l1))
    ceiling = floor_fourth_root + (floor_fourth_root**4 < fourth_power_l1)
    return ceiling, fourth_power_l1


def compile_groups(model, intervals, midpoint):
    order, linear, edge = layout.compile_weights(model)
    masks = layout.masks(DEGREE, STRIDE, linear, edge)
    groups = []
    input_l1 = layout.FEATURES * 16
    for group, (linear_mask, edge_mask) in enumerate(masks):
        first = group * STRIDE
        interval_group = intervals[first:first + STRIDE]
        centers = midpoint[first:first + STRIDE]
        centered = [(lo - center, hi - center) for (lo, hi), center in zip(interval_group, centers, strict=True)]
        score_radius = max(max(-lo, hi) for lo, hi in centered)
        root_magnitude, fourth_power_l1 = spectral_bound(edge_mask)
        linear_norm, edge_norm = l1(linear_mask), l1(edge_mask)
        gradient_bound = linear_norm + 2 * input_l1 * edge_norm
        groups.append({
            "classes": list(range(first, first + STRIDE)),
            "centered_score_intervals": centered,
            "centered_score_radius": score_radius,
            "linear_mask_l1": linear_norm,
            "edge_mask_l1": edge_norm,
            "gradient_l1_upper_bound": gradient_bound,
            "edge_adjoint_product_squared_l1": fourth_power_l1,
            "edge_spectral_norm_upper_bound": root_magnitude,
            "linear_error_upper_bound": FRESH_ERROR * gradient_bound,
            "quadratic_error_upper_bound": root_magnitude * DEGREE * FRESH_ERROR**2,
        })
    return order, masks, groups


def guaranteed_bgv(model, model_hash):
    basis = joint_basis(model, model_hash)
    aggregate = basis["sum_coefficients"]
    transformed = {name: [*model[name][:-1], aggregate[name]] for name in ("linear", "edge", "bias")}
    ranges = [(row["min"], row["max"]) for row in model["ranges"][:-1]]
    ranges.append((basis["sum_range"]["min"], basis["sum_range"]["max"]))
    center = basis["plan"]["midpoint"]
    modulus = basis["plan"]["first_batching_primes"][str(DEGREE)]
    _, _, groups = compile_groups(transformed, ranges, center)
    for group in groups:
        radius = group["centered_score_radius"]
        if 2 * radius >= modulus:
            raise ValueError("a transformed coordinate does not fit its plaintext residue")
        group["required_strict_q_lower_bound"] = 2 * (
            radius + modulus * group["linear_error_upper_bound"] + modulus**2 * group["quadratic_error_upper_bound"]
        )
    lower_bound = max(group["required_strict_q_lower_bound"] for group in groups)
    passing = [q for q in BGV_Q if lower_bound < q]
    if not passing:
        raise ValueError("no screened one-prime BGV modulus is certified")
    return {
        "plaintext_modulus": modulus,
        "retained_original_scores": list(range(9)),
        "last_coordinate": "sum of ten original scores",
        "joint_inverse_fixture_records_checked": basis["released_score_vectors_checked"],
        "centers": center,
        "groups": groups,
        "screened_primes": [{"q": q, "bit_length": q.bit_length(), "passes": lower_bound < q} for q in BGV_Q],
        "strict_q_lower_bound": lower_bound,
        "selected_q": passing[0],
        "selected_q_bit_length": passing[0].bit_length(),
        "selected_q_centering_margin_doubled": passing[0] - lower_bound,
    }


def guaranteed_ckks(groups):
    q = prod(CKKS_Q)

    def numerator(group, scale):
        return group["linear_error_upper_bound"] * scale + group["quadratic_error_upper_bound"]

    scale = 1
    while any(4 * numerator(group, scale) > scale**2 for group in groups):
        scale *= 2
    for group in groups:
        upper = numerator(group, scale)
        required = 2 * (group["centered_score_radius"] * scale**2 + upper)
        if q <= required:
            raise ValueError("certified CKKS scale does not fit the balanced coefficient modulus")
        group["raw_score_error_numerator_at_selected_scale"] = upper
        group["required_strict_q_lower_bound_at_selected_scale"] = required
    lower_bound = max(group["required_strict_q_lower_bound_at_selected_scale"] for group in groups)
    return {
        "q": CKKS_Q,
        "q_product": q,
        "q_product_bit_length": q.bit_length(),
        "strict_q_lower_bound": lower_bound,
        "narrower_balanced_q": NARROWER_BALANCED_CKKS_Q,
        "narrower_balanced_profile_passes_bound": lower_bound < prod(NARROWER_BALANCED_CKKS_Q),
        "selected_scale": scale,
        "selected_input_log2_scale": scale.bit_length() - 1,
        "smallest_dyadic_scale_status": "smallest satisfying these public norm bounds",
        "raw_score_error_denominator_at_selected_scale": scale**2,
        "groups": groups,
    }


def maximum_scale(q, radius):
    scale = 1
    if q <= 2 * (radius + 1):
        raise ValueError("modulus has no scale for the declared centered score radius")
    while 2 * (radius + 1) * (2 * scale)**2 < q:
        scale *= 2
    return scale


def one_limb_witness(model, order, masks, groups):
    target = 0
    case = model["cases"][0]
    linear, edge = masks[0]
    encoded = layout.encoded_image(case["pixels"], order, DEGREE, STRIDE)
    gradient = linear.copy()
    for index, value in ring_product(edge, encoded).items():
        gradient[index] = gradient.get(index, 0) + 2 * value

    # Align the error with the selected coordinate's signed reversal of
    # the gradient. A global sign flip leaves the quadratic error fixed.
    unit_noise = {}
    for i in range(DEGREE):
        index, sign = layout.signed_monomial(target - i, DEGREE)
        unit_noise[i] = 1 if sign * gradient.get(index, 0) >= 0 else -1
    quadratic = FRESH_ERROR**2 * layout.product_coordinate(
        ring_product(unit_noise, unit_noise), edge, target, DEGREE
    )
    flip = 1 if quadratic >= 0 else -1
    noise = {i: flip * FRESH_ERROR * value for i, value in unit_noise.items()}
    linear_error = layout.product_coordinate(gradient, noise, target, DEGREE)
    if abs(linear_error) != FRESH_ERROR * l1(gradient) or linear_error * quadratic < 0:
        raise ValueError("witness error is not aligned with both terms")

    radius = max(group["centered_score_radius"] for group in groups)
    largest_scale = maximum_scale(SINGLE_LIMB_LIMIT, radius)
    if 4 * abs(linear_error) <= largest_scale:
        raise ValueError("witness does not force a precision failure at the largest one-limb scale")
    word = case["scores"][target] - model["midpoint"][target]

    def phase_envelope(scale):
        return abs(word) * scale**2 + abs(linear_error) * scale + abs(quadratic)

    # At and above this scale, the declared score guard alone ensures
    # no wrap. Below it, an absolute modulus floor suffices.
    scale_using_score_guard = 1
    while phase_envelope(scale_using_score_guard) > (radius + 1) * scale_using_score_guard**2:
        scale_using_score_guard *= 2
    small_scale_q_floor = 1
    if scale_using_score_guard > 1:
        small_scale_q_floor = 2 * phase_envelope(scale_using_score_guard // 2) + 1

    q = BGV_Q[-1]
    scale = maximum_scale(q, radius)
    phase = word * scale**2 + linear_error * scale + quadratic
    if 2 * abs(phase) >= q:
        raise ValueError("named CKKS witness wraps at its target coefficient")
    positive_mask = sum(1 << i for i, value in noise.items() if value > 0)
    return {
        "source": "deterministically constructed coefficient-error vector",
        "fixture_index": 0,
        "target_class": target,
        "centered_score": word,
        "error_coefficients": "positive bit at index i means +19, zero bit means -19",
        "positive_coefficient_mask_little_endian_hex": positive_mask.to_bytes(DEGREE // 8, "little").hex(),
        "linear_term": linear_error,
        "quadratic_term": quadratic,
        "single_limb_exclusive_q_upper_bound": SINGLE_LIMB_LIMIT,
        "single_limb_inclusive_q_lower_bound_for_no_wrap": small_scale_q_floor,
        "largest_dyadic_scale_under_declared_score_guard": largest_scale,
        "smallest_scale_where_score_guard_alone_prevents_wrap": scale_using_score_guard,
        "named_q": q,
        "named_profile_scale": scale,
        "named_profile_phase_before_centering": phase,
        "named_profile_absolute_error_numerator": abs(linear_error * scale + quadratic),
        "named_profile_absolute_error_denominator": scale**2,
    }


def run():
    raw = layout.MODEL.read_bytes()
    model = json.loads(raw)
    digest = sha256(raw).hexdigest()
    ranges = [(row["min"], row["max"]) for row in model["ranges"]]
    order, masks, groups = compile_groups(model, ranges, model["midpoint"])
    return {
        "schema": "mollu/batch-044-coefficient-precision/v1",
        "model_sha256": digest,
        "ring_degree": DEGREE,
        "class_stride": STRIDE,
        "input_pixel_interval": [0, 16],
        "assumed_symmetric_fresh_error_coefficient_interval": [-FRESH_ERROR, FRESH_ERROR],
        "scope": "exact conditional norm bounds and an admissible phase witness",
        "bgv": guaranteed_bgv(model, digest),
        "ckks": guaranteed_ckks(groups),
        "ckks_one_limb_witness": one_limb_witness(model, order, masks, groups),
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
