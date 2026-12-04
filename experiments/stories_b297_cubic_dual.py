"""Check the exact fixed-branch cubic-weight infeasibility certificate."""

from fractions import Fraction as F
from hashlib import sha256
import json
from math import isqrt, prod

from experiments import stories_b295_power_collision as phase
from experiments import stories_b296_preangle_bypass as branches


SPEC = phase.ROOT / "research/batches/297-cubic-dual-spec.md"
RECEIPT = phase.ROOT / "benchmarks/batch-297-cubic-dual.json"
B296_SHA = "4b3d3abe63934ab17c8144ded34f8abb5c19f2dfb55e23e8f2d37604c21f9faa"
COSINE_UNIT = 2**30
A_DEGREE = 14
B_DEGREE = 3


def root_enclosure(x):
    unit = 2**128
    scaled = x*unit**2
    n = isqrt(scaled.numerator//scaled.denominator)
    assert n**2 <= scaled < (n+1)**2
    return F(n, unit), F(n+1, unit)


def branch_cuts():
    lo, hi = root_enclosure(F(1, 2))
    positive = [(F(1), F(1)), (root_enclosure((1+lo)/2)[0], root_enclosure((1+hi)/2)[1]),
                (lo, hi), (root_enclosure((1-hi)/2)[0], root_enclosure((1-lo)/2)[1]), (F(0), F(0))]
    return positive+[(-upper, -lower) for lower, upper in reversed(positive[:-1])]


def constraint(row, amplitude, q, scale, cuts, coeffs, roster):
    k, e, side = row["carry"], F(row["energy"]), row["side"]
    assert -16 <= k <= 16 and e in roster and side in (-1, 1)
    t = phase.nearest((k+amplitude*e)*F(scale, 18))
    shifted = t+phase.nearest(F(-scale, 72))
    numerator = 2*shifted**2-scale**2
    w = phase.nearest(F(numerator,q[13]))
    assert 2*abs(numerator) < prod(q[:14]) and 2*abs(w) < prod(q[:13])
    branch = branches.branch((k+amplitude*e-F(1, 4))/4)

    y = F(row["outward_cosine_dyadic"],COSINE_UNIT)
    assert cuts[branch+1][1] < y < cuts[branch][0]
    sine = y
    for _ in range(3):
        sine = 2*sine**2-1
    assert -branches.CHART < sine < branches.CHART
    output = coeffs[-1]
    for c in reversed(coeffs[:-1]):
        output = output*sine+c
    target_lo, target_hi = (
        F(n,phase.TARGET_UNITS) for n in phase.target_enclosure(e)
    )
    if side == (-1)**branch:
        assert output < target_lo-phase.GATE
    else:
        assert output > target_hi+phase.GATE

    entries = [side*w**i for i in range(A_DEGREE+1)]
    entries.extend(side*t*w**i for i in range(B_DEGREE+1))
    return entries, side*y


def solve(matrix):
    size = len(matrix)
    m = [list(map(F, row)) for row in matrix]
    for j in range(size):
        i = next(i for i in range(j,size) if m[i][j])
        m[i], m[j] = m[j], m[i]
        pivot = m[j][j]
        m[j] = [x/pivot for x in m[j]]
        for i in range(size):
            if i != j and m[i][j]:
                v = m[i][j]
                m[i] = [x-v*y for x,y in zip(m[i],m[j],strict=True)]
    return [row[-1] for row in m]


def replay(support):
    prior = phase.pinned("batch-296-preangle-bypass.json", B296_SHA)
    archive = phase.pinned("batch-295-power-collision.json",prior["b295_sha256"])
    seed = phase.pinned("batch-291-compact-factor.json",archive["b291_sha256"])["seed"]
    fit = phase.pinned("batch-272-fused-inverse.json",prior["f40_sha256"])
    poly = next(x for x in fit["fits"] if x["degree"] == 15)
    coeffs = [F(int(n),2**40) for n in poly["quantized_monomial_numerators_in_2^-40"]]
    assert F(prior["derivative_upper"]) == branches.derivative_upper_bound() < 0
    roster = {F(j,16) for j in range(-16,17)} | {-1+F(j,8192) for j in range(8)}
    assert len(roster) == 40
    count = A_DEGREE+B_DEGREE+2
    assert len(support) == count+1
    assert len({(row["carry"], row["energy"], row["side"]) for row in support}) == count+1
    cuts = branch_cuts()
    lhs, rhs = zip(*(
        constraint(row,F(archive["amplitude"]),seed["q"],seed["input_scale"],cuts,coeffs,roster)
        for row in support
    ),strict=True)
    columns = list(zip(*lhs,strict=True))
    weights = solve([list(col[:-1])+[-col[-1]] for col in columns])+[F(1)]
    assert all(w > 0 for w in weights)
    assert all(sum(w*x for w,x in zip(weights,col,strict=True)) == 0 for col in columns)
    contradiction = sum(w*x for w,x in zip(weights,rhs,strict=True))/sum(weights)
    assert contradiction < -F(49,10**7)
    return {
        "schema": "mollu/b297-cubic-dual/v1",
        "spec_sha256": sha256(SPEC.read_bytes()).hexdigest(),
        "b296_sha256": B296_SHA,
        "roster_size": len(roster)*33,
        "cosine_unit": COSINE_UNIT,
        "even_degree": A_DEGREE,
        "weight_degree": B_DEGREE,
        "coefficient_columns": len(columns),
        "strictly_positive_weights": len(weights),
        "support": support,
        "normalized_weighted_upper_bound": str(contradiction),
    }


if __name__ == "__main__":
    receipt = json.loads(RECEIPT.read_text())
    assert receipt == replay(receipt["support"]), "B297 certificate changed"
