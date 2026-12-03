"""Independent subring probe of one honest public BGV scale change."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import prod
from pathlib import Path

from experiments.stories_b219_small_field_receiver import fixture_bytes


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
B250 = BENCH / "batch-250-split-rms-energy.json"
B170 = BENCH / "batch-170-residual-rms-fixture.json"
SPEC = ROOT / "research/batches/257-unit-drop-scale-spec.md"
ARCHIVE = BENCH / "batch-257-unit-drop-scale.json"
DONOR_SHA = "577150b848404c9cc44b04f110ad1590f76991b27563fb86fd6441fcf67d2554"
FIXTURE_SHA = "17729e06b0fc164037f0d033f07269fa5da5287dc998b679e1f3f917b68b8dc0"
MODEL_SHA = "70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e"
SUBRING, QUERY, FEATURES, FRACTION = 4096, 32, 64, 22
GATE, EPSILON = Fraction(1, 2000), Fraction(1, 100000)


def center(x, modulus):
    residue = x % modulus
    return residue-modulus if 2*residue > modulus else residue


def rounded(x, bits):
    return round(Fraction(x, 1 << bits))


def chart(energy):
    return (energy+64*EPSILON)/7


def public_targets(fixture, archive):
    residual, energy = [], []
    references = [[], []]
    residual_gates = [Fraction(0), Fraction(0)]
    for row, model in zip(fixture["rows"], archive["pairs"], strict=True):
        assert row["tokens"] == model["tokens"] and row["skip_target"] == model["skip"]
        gain = [(x << 16)+y for x, y in zip(*row["gain"], strict=True)]
        coarse_gain = [rounded(x, 23) for x in gain]
        prepared, original, samples = [], [], []
        for i, ds in enumerate(row["differences"]):
            merged = row["mean"][i]+(row["skip_f13"][i] << 17)
            partials = [rounded(v, 1)*g+rounded(merged, 11) for g, v in zip(coarse_gain, ds, strict=True)]
            samples.append(sum(partials))
            a = Fraction((merged << 16)+sum(x*y for x, y in zip(gain, ds, strict=True)), 1 << 46)
            b = Fraction(row["projection_target"][i])+Fraction(row["skip_target"][i])
            prepared.append(a)
            original.append(b)
            residual_gates = [max(old, abs(Fraction(samples[-1], 1 << FRACTION)-target))
                              for old, target in zip(residual_gates, (a, b), strict=True)]
        residual.append(samples)
        energy.append(sum(x*x for x in samples)-(9 << (2*FRACTION)))
        references[0].append(chart(sum(a*a for a in prepared)-9))
        archive_energy = Fraction(model["model_energy"])
        assert abs(sum(b*b for b in original)/64+EPSILON-archive_energy) <= archive_energy*Fraction(256, 1 << 52)
        references[1].append((64*archive_energy-9)/7)
    assert len(residual) == len(energy) == QUERY and all(e <= GATE for e in residual_gates)
    original_gate = assess(energy, references)
    assert original_gate["failed_query_count"] == 0
    return residual, energy, references, {"max_residual_error_prepared_original": list(map(str, residual_gates)),
                                         "ideal_energy": original_gate}


def inverse_negacyclic(samples, root, field):
    """Decimation-in-frequency inverse, with a direct coefficient spot check."""
    n = len(samples)
    work = samples[:]
    omega_inverse = pow(root, -2, field)
    span = n
    while span > 1:
        half = span//2
        generator = pow(omega_inverse, n//span, field)
        for start in range(0, n, span):
            twiddle = 1
            for i in range(start, start+half):
                a, b = work[i], work[i+half]
                work[i] = (a+b) % field
                work[i+half] = (a-b)*twiddle % field
                twiddle = twiddle*generator % field
        span = half
    inv = pow(n, -1, field)
    bits = (n-1).bit_length()
    result = [center(inv*work[int(f"{k:0{bits}b}"[::-1], 2)]*pow(root, -k, field), field) for k in range(n)]
    for k in (0, 1, 2, 327, n-1):
        direct = sum(x*pow(root, -(2*j+1)*k, field) for j, x in enumerate(samples))
        assert result[k] == center(inv*direct, field)
    return result


def encode_residual(residual, field, scale, root):
    samples = [None]*SUBRING
    for feature in range(FEATURES):
        for query in range(QUERY):
            j = query+QUERY*feature
            exponent = pow(5, j, 2*SUBRING)
            for signed in (exponent, 2*SUBRING-exponent):
                i = (signed-1)//2
                assert samples[i] is None
                samples[i] = residual[query][feature]*scale % field
    assert all(x is not None for x in samples)
    return inverse_negacyclic(samples, root, field)


def coefficient_of_square(poly, degree):
    return sum(poly[j]*poly[degree-j] for j in range(degree+1))-sum(
        poly[j]*poly[len(poly)+degree-j] for j in range(degree+1, len(poly)))


def query_readout(folded, root, field):
    result = []
    for q in range(QUERY):
        x = pow(root, FEATURES*pow(5, q, 2*SUBRING), field)
        value = 0
        for term in reversed(folded):
            value = (x*value+term) % field
        result.append(value)
    return result


def field_test(scale, field, q0, residual, energy, tokens):
    least_nonsquare = next(x for x in range(2, field) if pow(x, (field-1)//2, field) == field-1)
    root = pow(least_nonsquare, (field-1)//(2*SUBRING), field)
    assert pow(root, SUBRING, field) == field-1
    # In the subring, multiplying exponents by 5^32 fixes exactly multiples of 64.
    shift = pow(5, QUERY, 2*SUBRING)
    assert all((k*shift % (2*SUBRING) == k) == (k % FEATURES == 0) for k in range(SUBRING))
    a = encode_residual(residual, field, scale, root)
    folded = [FEATURES*coefficient_of_square(a, k) for k in range(0, SUBRING, FEATURES)]
    folded[0] -= center((9 << (2*FRACTION))*scale*scale, field)
    expected = [x*scale*scale % field for x in energy]
    assert query_readout(folded, root, field) == expected
    centered = [center(x, q0) for x in folded]
    observed = query_readout(centered, root, field)
    failures = [(i, x, y) for i, (x, y) in enumerate(zip(expected, observed, strict=True)) if x != y]
    witness = None
    if failures:
        i, before, after = failures[0]
        witness = {"expected": before, "actual": after, "tokens": tokens[i]}
    return {"after_drop_scale": scale, "square_scale": scale*scale % field,
            "maximum_unwrapped_coefficient": max(map(abs, folded)),
            "wrapped_energy_coefficients": sum(x != y for x, y in zip(folded, centered, strict=True)),
            "wrong_query_field_energies": len(failures), "first_wrong_query": witness}, [
                x*pow(scale*scale, -1, field) % field for x in observed]


def assess(integers, reference):
    values = [chart(Fraction(x, 1 << (2*FRACTION))) for x in integers]
    errors = [[abs(a-b) for a, b in zip(values, axis, strict=True)] for axis in reference]
    passed = [max(x, y) <= GATE and -1 < e < 1 for x, y, e in zip(*errors, values, strict=True)]
    return {"max_energy_error_prepared_original": [str(max(x)) for x in errors],
            "failed_query_count": passed.count(False), "outside_chart_count": sum(not -1 < v < 1 for v in values)}


def release(fields, values):
    modulus = prod(fields)
    factors = [modulus//t*pow(modulus//t, -1, t) for t in fields]
    return [center(sum(x*y for x, y in zip(v, factors, strict=True)), modulus) for v in zip(*values, strict=True)]


def run():
    raw, f, m = B250.read_bytes(), fixture_bytes(), B170.read_bytes()
    assert tuple(sha256(x).hexdigest() for x in (raw, f, m)) == (DONOR_SHA, FIXTURE_SHA, MODEL_SHA)
    donor, fixture = json.loads(raw), json.loads(f)
    residual, energy, references, gates = public_targets(fixture, json.loads(m))
    assert all(donor[k]["gain_difference_bits"] == [10, 12] for k in ("best_one", "best_two"))
    tokens = [r["tokens"] for r in fixture["rows"]]
    reports, old_residues, new_residues, prime_roster = [], [], [], []
    for case in donor["canonical_early_drop_witnesses"]:
        t, q0, d = case["field"], case["q0"], case["dropped_prime"]
        old_scale, gain_scale = pow(d, -1, t), d % t
        assert old_scale == case["after_drop_scale"] and gain_scale*old_scale % t == 1
        old, old_reply = field_test(old_scale, t, q0, residual, energy, tokens)
        unit, new_reply = field_test(1, t, q0, residual, energy, tokens)
        for key in ("wrapped_energy_coefficients", "wrong_query_field_energies", "first_wrong_query"):
            assert old[key] == case[key]
        assert old["maximum_unwrapped_coefficient"] == case["zero_error_canonical_energy_peak"]
        reports.append({"field": t, "q": [q0, d], "b250_unit_input_scales": old,
                        "unit_after_drop": unit, "candidate_input_scales_gain_difference_mean": [gain_scale, 1, gain_scale]})
        old_residues.append(old_reply)
        new_residues.append(new_reply)
        prime_roster.append(t)
    releases = []
    for indices in ([0], [1, 2]):
        ts = [prime_roster[i] for i in indices]
        releases.append({"fields": ts, "b250_original_scale": assess(release(ts, [old_residues[i] for i in indices]), references),
                         "unit_after_drop": assess(release(ts, [new_residues[i] for i in indices]), references)})
    return {"schema": "mollu/batch-257/unit-drop-scale/v1", "subring_degree": SUBRING, "physical_degree": 4*SUBRING,
            "prepared_accuracy": gates, "fields": reports, "trusted_releases": releases,
            "source_sha256": {str(p.relative_to(ROOT)): sha256(p.read_bytes()).hexdigest()
                              for p in (SPEC, Path(__file__), B250, B170)}, "prepared_fixture_sha256": FIXTURE_SHA}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    out = json.dumps(run(), sort_keys=True, indent=2, allow_nan=False)+"\n"
    if args.verify:
        if out != ARCHIVE.read_text():
            raise SystemExit("B257 exact receipt differs")
    else:
        print(out, end="")


if __name__ == "__main__":
    main()
