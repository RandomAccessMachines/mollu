"""Exact reachability and scalar costs of the B222 carry-only repair."""
import argparse
import json
from fractions import Fraction
from hashlib import sha256

from experiments.periodic_state_screen import center, digest, nearest, read


P, GRID, WIDTH = 4503599627763713, 64, 33
CARRY_FIELD = 65537
FIELDS = (193, 257, 449, 577, 1153, 1217, 1249, 1409, 1601)
NATIVE = "benchmarks/batch-220-protected-carrier-native.json"
ARCHIVE = "benchmarks/batch-222-carrier-carry.json"


def carry(terms, grid):
    assert len(terms) == WIDTH and all(abs(u) <= P//2 for u in terms)
    z = sum(terms)
    eta = center(z, P)
    k = (z-eta)//P
    v = sum(nearest(Fraction(grid*u, P)) for u in terms)
    recovered = nearest(Fraction(v, grid))
    assert 2*abs(P*v-grid*z) <= WIDTH*P
    return dict(terms=terms, grid=grid, v=v, lifted_z=z, eta=eta, carry=k, recovered=recovered)


def physical_witness(k, r, *, zero_body=False):
    """Realize a guarded plateau point using the body and H32 positive terms."""
    v = GRID*k + r
    active = WIDTH - int(zero_body)
    lower, extra = divmod(v, active)
    words = [lower]*(active-extra) + [lower+1]*extra
    # Keep each rounding residual within half a cell. Moving at most 0.499
    # per word toward the center preserves the P/6 bound at r=±27 with 33 words.
    displacement = min(Fraction(abs(r)), Fraction(499*active, 1000))
    if r > 0:
        displacement = -displacement
    terms = [nearest(Fraction(P, GRID)*(w + displacement/active)) for w in words]
    if zero_body:
        terms.insert(0, 0)
    result = carry(terms, GRID)
    assert 6*abs(result["eta"]) <= P and result["carry"] == k
    assert result["v"] == v and result["recovered"] == k
    return result


def modular_interpolation_degree(points, field):
    """Exact Newton coefficients; the prefix bases are monic and distinct."""
    x, difference = map(list, zip(*points, strict=True))
    distance_inverses = [0] + [pow(d, -1, field) for d in range(1, x[-1]-x[0]+1)]
    for width in range(1, len(x)):
        for i in range(len(x)-1, width-1, -1):
            difference[i] = (difference[i]-difference[i-1]) * distance_inverses[x[i]-x[i-width]] % field
    degree = max(i for i, coefficient in enumerate(difference) if coefficient)
    for address, expected in points:
        value = difference[degree]
        for i in range(degree-1, -1, -1):
            value = ((address-x[i])*value + difference[i]) % field
        assert value == expected % field
    return degree, difference[degree]



def two_tap_table():
    # The 64 addresses are 16 coefficients apart in the degree-512
    # double cover. Use two nonoverlapping antiperiodic tracks.
    n, step = 512, 16
    table = [0]*n
    for value in range(32):
        table[step*value] = 1
        table[step*value+1] = value
    checks = 0
    for value in range(64):
        taps = [table[(step*value+j) % n] * (1 if value < 32 else -1) for j in (0, 1)]
        sign, low = taps
        assert sign*low+16*(1-sign) == value
        for field in FIELDS:
            # A single signed track with a fixed offset would require
            # the same antipodal sum at r=0 and at r=1.
            assert (0+32-1-33) % field != 0
            assert (sign*low+16*(1-sign)-value) % field == 0
            checks += 1
    return {"n": n, "address_stride": step, "tap_indices": [0, 1],
            "field_checks": checks, "encrypted_lookup_executed": False}


def analyze():
    narrow = [
        carry([P//64+1]*17 + [-(P//64)]*16, 32),
        carry([3*P//64]*17 + [P//64]*16, 32),
    ]
    assert all(w["v"] == 17 and 6*abs(w["eta"]) <= P for w in narrow)
    assert [w["carry"] for w in narrow] == [0, 1]
    witness = {k*GRID+r: physical_witness(k, r)
               for k in range(-16, 17) for r in range(-27, 28)}
    collisions = {}
    narrow_plateaus = {v: w["carry"] for v, w in witness.items() if abs(v-GRID*w["carry"]) <= 16}
    for field in FIELDS:
        x, y = min(((x, x+field) for x in narrow_plateaus if x+field in narrow_plateaus),
                   key=lambda entry: (max(map(abs, entry)), entry[0]))
        k, h = narrow_plateaus[x], narrow_plateaus[y]
        first = physical_witness(k, x-GRID*k, zero_body=True)
        second = physical_witness(h, y-GRID*h, zero_body=True)
        shifted = second["terms"].copy()
        shifted[1] += center(first["lifted_z"]-second["lifted_z"], field)
        second = carry(shifted, GRID)
        assert second["carry"] == h and second["v"] == y and 6*abs(second["eta"]) <= P
        assert first["terms"][0] == second["terms"][0] == 0
        assert x % field == y % field
        assert first["lifted_z"] % field == second["lifted_z"] % field
        assert first["eta"] % field != second["eta"] % field
        # The two H32 secrets select disjoint 32-word blocks of a single
        # public mask. Their shared public body is zero.
        collisions[str(field)] = {"common_v_residue": x % field,
                                  "common_z_residue": first["lifted_z"] % field,
                                  "first": first, "second": second}

    residue_reconstruction_checks = 0
    for v, proof in witness.items():
        remainder = (v+32) % GRID
        assert (v+32-remainder)//GRID == proof["carry"]
        for field in FIELDS:
            k = (v+32-remainder)*pow(GRID, -1, field) % field
            assert (proof["lifted_z"]-P*k) % field == proof["eta"] % field
            residue_reconstruction_checks += 1

    points = [(v, w["carry"]) for v, w in witness.items()]
    roots = [v for v in witness if v+1 in witness and witness[v+1]["carry"] == witness[v]["carry"]]
    assert len(roots) == 33*54
    assert len({v % CARRY_FIELD for v in witness}) == len(witness)
    degree, top = modular_interpolation_degree(points, CARRY_FIELD)
    assert degree >= len(roots)+1
    bound = Fraction(1, 6) + Fraction(WIDTH, 2*GRID)
    assert bound < Fraction(1, 2)
    raw = read(NATIVE)
    observed = max(abs(int(row["raw_chart_error_at_constant"])) for lane in raw["results"] for row in lane["outputs"])
    assert 6*observed < P
    return {
        "schema": "mollu/batch-222/centered-carry/v1",
        "p": P, "active_ternary_mask_terms": WIDTH-1, "chart_error_assumption_in_P_units": "1/6",
        "declared_grid": GRID, "sufficient_distance_in_carry_units": str(bound),
        "sampled_max_chart_error": observed, "calibration_native_sha256": digest(NATIVE),
        "narrower_grid_witness": narrow, "same_field_carry_collisions": collisions,
        "constructively_reachable": len(witness),
        "witnesses_sha256": sha256(json.dumps(witness, sort_keys=True).encode()).hexdigest(),
        "large_field": CARRY_FIELD, "adjacent_shift": 1, "forced_translation_roots": len(roots),
        "polynomial_degree_floor": len(roots)+1, "exact_minimum_polynomial_degree": degree,
        "newton_leading_coefficient": top, "ordinary_binary_multiplicative_depth_floor": (degree-1).bit_length(),
        "shared_low_six_bit_residue_checks": residue_reconstruction_checks,
        "two_tap_next_control": two_tap_table(),
        "encrypted_carry_measured": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = analyze()
    if args.verify:
        assert result == read(ARCHIVE)
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
