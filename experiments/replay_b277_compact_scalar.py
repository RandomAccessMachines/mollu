"""Check B277's compact modulus inventory and exact failing scale guard."""

from fractions import Fraction
from hashlib import sha256
from itertools import count, islice, product
import json
import math
from pathlib import Path

from experiments.execution_provenance import require, strict_json
from experiments.projected_trace_storage_screen import prime64


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"


def scale_ratios8(q, log_scale):
    scale = 2**log_scale
    powers = {1: Fraction(scale)}
    for used, power in enumerate((2, 4, 8, 16, 32)):
        powers[power] = powers[power//2]**2 / q[14-used]
    target8 = scale*q[6]*q[7]**2*q[8]**4
    first_baby8 = target8 * (q[9]*q[10]*q[11]*q[12]/(powers[32]*powers[16]*powers[8]))**8
    later_baby8 = target8 * (q[9]*q[11]/(powers[32]*powers[8]))**8
    six = Fraction(scale**6, q[14]**2*q[13]**2*q[12])
    return powers[2]**8 / first_baby8, six**8 / later_baby8


def shortened_cosine(q):
    stock = strict_json((BENCH / "batch-268-stock-refresh-screen-raw.json").read_bytes())["profiles"][47]
    result = strict_json((BENCH / "batch-272-fused-inverse.json").read_bytes())
    cosine = list(map(Fraction, stock["cos_exact_dyadic"]))
    require(cosine[58] != cosine[62], "the first rejected power must have a nonzero coefficient")
    baseline = result["high_sine"]["errors_after_base_and_each_double_angle_upper"]
    a = Fraction(result["ideal_scalar_contract"]["a"])
    require((16 + a + Fraction(1, 4)) / 18 < 1, "carry domain exceeds the Chebyshev interval")
    tail = sum(map(abs, cosine[29:]))
    require(cosine[28] and tail < Fraction("4.606e-8"), "wrong exploratory degree-28 cosine")
    error = Fraction(baseline[0]) + tail
    for _ in range(3):
        error = 4*error + 2*error**2
    require(Fraction(result["stock_sine_magnitude_upper"]) + error < Fraction(41, 64),
            "the shortened sine exceeds the fused fit guard")
    fit = next(row for row in result["fits"] if row["degree"] == 15)
    final = Fraction(fit["fit_uniform_error_upper"]) + Fraction(result["inverse_sine_derivative_upper"])*error
    require(final <= Fraction("0.000177025"), "degree-28 reference no longer clears the stated analytic bound")
    p0 = 9007199252840449
    require(p0 % 32768 == 1 and prime64(p0) and p0 not in q and math.prod(q[:-1])*p0 < 2**422,
            "wrong optimistic thirteen-limb high basis")
    return {"degree": 28, "modeled_levels_after_cts": 12, "ideal_inverse_error_upper": "0.000177025",
            "fewer_limb_ordinary_log2qp_upper_with_original_p0": 422}


def replay():
    raw = (BENCH / "batch-277-compact-scalar.json").read_bytes()
    require(sha256(raw).hexdigest() == "e7ef9b17f627742d6711e86252836da4222a2cdb905849991abde63fbb253a41",
            "wrong B277 archived execution")
    receipt = strict_json(raw)
    for name, field in (("batch-268-stock-refresh-screen-raw.json", "stock_sha256"),
                        ("batch-272-fused-inverse.json", "fused_sha256")):
        require(sha256((BENCH / name).read_bytes()).hexdigest() == receipt[field], "wrong coefficient inputs")
    q, (p,) = receipt["q"], receipt["p"]
    require(q[:2] == [36028797017456641, 9007199253921793] and
            all(type(x) is int and x % 32768 == 1 and prime64(x) for x in q),
            "wrong N16384 splitting Q prefix")
    require(q[2:] == list(islice((n for n in count(32769, 32768) if prime64(n)), 14)),
            "wrong compact Q additions")
    qp = math.prod(q)*p
    ceiling = (2**430-1) // math.prod(q)
    require(ceiling == 522451131083 and p == next(n for n in range(ceiling-(ceiling-1)%32768, 0, -32768)
                                                 if prime64(n)),
            "wrong compact P selection")
    require(p not in q and int(receipt["qp_product"]) == qp < 2**430,
            "incorrect exact QP exposure")
    require((receipt["input_level"], receipt["input_scale"], receipt["gate"]) == (14, 2**23, 5e-4),
            "wrong frozen input")
    require([(x["carry"], x["energy"]) for x in receipt["points"]] ==
            list(product((-16, -3, 0, 3, 16), (-1, -249/256, 0, 1))), "incorrect public point roster")
    require(receipt["status"] == "stock_sine_api_failure" and
            "polynomial[2]: cannot MulThenAdd: op0.Scale > opOut.Scale" in receipt["api_error"] and
            "max_complex_inverse_error" not in receipt and "max_complex_sine_error" not in receipt,
            "a different computation or stage was submitted")
    first23, later23 = scale_ratios8(q, 23)
    first22, later22 = scale_ratios8(q, 22)
    _, later21 = scale_ratios8(q, 21)
    require(first23 > 2**(8*55) and first22 < 1 and later23 > 2**(8*61) and later21 < 1 < later22,
            "exact stock scale guards do not support the recorded disposition")
    return {"status": receipt["status"], "first_guard_gap_over_bits": 55,
            "later_guard_maximum_integer_log_scale": 21, "ring_degree": 16384,
            "auxiliary_prime": p, "public_points": len(receipt["points"]),
            "exploratory_shortened_cosine": shortened_cosine(q)}


if __name__ == "__main__":
    print(json.dumps(replay(), sort_keys=True))
