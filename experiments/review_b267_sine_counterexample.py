"""Independent rational witness for B267's strict-R8 ideal sine-only gate."""

from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys


def atan_bounds(a, terms):
    partial = sum(F((-1) ** k, (2 * k + 1) * a ** (2 * k + 1)) for k in range(terms))
    next_partial = partial + F((-1) ** terms, (2 * terms + 1) * a ** (2 * terms + 1))
    return min(partial, next_partial), max(partial, next_partial)


def main(path):
    data = path.read_bytes()
    digest = sha256(data).hexdigest()
    assert digest == "70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e"
    rows = json.loads(data)["pairs"]
    assert len(rows) == 32
    # Duet's imaginary lane contains the last sixteen query energies, repeated.
    imag = [(64 * F(row["model_energy"]) - 9) / 7 for row in rows[16:]]
    mean = sum(imag) / len(imag)
    assert mean == F(-35263435282857255, 252201579132747776)
    q0, q1, ratio = 36028797017456641, 9007199253921793, 8
    tag = 1 << 51
    u = F(q0, ratio * tag)
    assert tag < F(q0, ratio) and F(3, 2) < u < F(5, 2)
    k = 2
    delta = F(7 * 2**102, q1)
    p = k * delta * mean / q0
    assert -F(1, ratio) < p < 0

    # Machin's identity and alternating arctangent bounds prove the two pi brackets.
    a, b = atan_bounds(5, 7), atan_bounds(239, 4)
    pi_lo, pi_hi = F(333, 106), F(22, 7)
    assert pi_lo < 16 * a[0] - 4 * b[1] < 16 * a[1] - 4 * b[0] < pi_hi
    x_lo, x_hi = 2 * pi_lo * abs(p), 2 * pi_hi * abs(p)
    assert 0 < x_lo < x_hi < 1
    # Divide sin(x) <= x - x^3/6 + x^5/120 by x>0, then bound with rational endpoints.
    lower = abs(mean) * (x_lo**2 / 6 - x_hi**4 / 120)
    gate = F(1, 2000)
    assert gate < F(859, 10**6) < lower
    return {
        "scope": "strict R8; zero incoming error; ideal sine-only EvalMod and exact linear amplitude correction",
        "b170_sha256": digest,
        "signed_duet_imaginary_mean": str(mean),
        "strict_tag_and_integer_multiplier": [tag, k],
        "signed_period_coordinate": str(p),
        "gate": str(gate),
        "rational_coefficient_error_lower_bound": str(lower),
        "certifies_some_complex_slot_error_strictly_above_gate": True,
    }


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1])), sort_keys=True, indent=2))
