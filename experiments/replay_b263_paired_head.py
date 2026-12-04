"""Verify B263's finite phase, lane identities and native both-state receipts."""

import argparse
import base64
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
from random import Random
import struct

from experiments.replay_b247_direct_prepared_ckks import FIXTURE_SHA256, check, load, valid_hash
from experiments.replay_b249_ckks_rms_energy import B170_SHA, references
from experiments.replay_b254_native_four_key_fold import parse_hex, replay as replay_control
from experiments.stories_b219_small_field_receiver import fixture_bytes


Q = (36028797017456641, 9007199253921793)
N = 4096
SLOTS = N // 2
PROFILE = {"no_p_radix16": ([], 16), "small_p_radix28": ([65537], 28),
           "small_p_singleton": ([274860982273], 0)}
SHIFTS = ((32,), (64,), (128,), (128, 128), (512,), (512, 512))
ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "experiments/quantized/stories_b263_small_ring_paired_heads_test.go"


def finite_phases():
    random = Random(263)
    for degree, modulus in ((4, 97), (8, 193), (16, 257)):
        def add(*values):
            return [sum(xs) % modulus for xs in zip(*values, strict=True)]

        def mul(a, b):
            # X^degree=-1, including nonzero wraps.
            return [sum(a[i]*b[j-i] if i <= j else -a[i]*b[degree+j-i] for i in range(degree)) % modulus
                    for j in range(degree)]

        def sample():
            return [random.randrange(modulus) for _ in range(degree)]

        for _ in range(32):
            secret = sample()
            left, right = ([tuple(sample() for _ in range(2)) for _ in range(4)] for _ in range(2))
            offset = tuple(sample() for _ in range(2))
            products = [(mul(a, c), add(mul(a, d), mul(b, c)), mul(b, d)) for (a, b), (c, d) in zip(left, right, strict=True)]
            c0, c1, c2 = (add(*column) for column in zip(*products, strict=True))
            phase = lambda ct: add(ct[0], mul(ct[1], secret))
            check(add(c0, mul(c1, secret), mul(c2, mul(secret, secret)), phase(offset)) ==
                  add(*(mul(phase(a), phase(b)) for a, b in zip(left, right, strict=True)), phase(offset)),
                  "B263 finite lazy-product phase")
    return {"seed": 263, "cases": 96, "ring_degrees": [4, 8, 16], "moduli": [97, 193, 257]}


def exact_fixture(prepared, archive):
    words, res, energy, _, _ = references(prepared, archive)
    shard_words = []
    for q, row in enumerate(prepared["rows"]):
        gains = [hi * 65536 + lo for hi,lo in zip(*row["gain"], strict=True)]
        for f, differences in enumerate(row["differences"]):
            pairs = []
            for j in range(4):
                a, b = gains[j], gains[j+4]
                c, d = differences[j], -differences[j+4]
                pairs.append((a*c-b*d, a*d+b*c))
            offset = row["mean"][f]*65536 + row["skip_f13"][f]*2**33
            coefficient = sum(pair[0] for pair in pairs) + offset
            check(Fraction(coefficient, 2**46) == res[0][64*q+f], "paired heads changed an exact prepared lane")
            shard_words.append(coefficient)
    check(sha256(struct.pack(f"<{len(shard_words)}q", *shard_words)).hexdigest() == words, "changed F46 lane digest")
    shifts = Counter({0: 1})
    for pieces in SHIFTS:
        shifted = Counter({(k + sum(pieces)) % SLOTS: count for k, count in shifts.items()})
        shifts += shifted
    check(shifts == Counter({32*f: 1 for f in range(64)}), "incorrect feature multiplicity")
    for i in range(SLOTS):
        check({(i+s)%SLOTS for s in shifts} == {q for q in range(i%32, SLOTS, 32)}, "fold crosses a query")
    return words, res, energy


def audit_wire(wire, name, primes, components, identities):
    n = N * len(primes) * 8 * components
    t = N * sum((q-1).bit_length() for q in primes) // 8 * components
    check((wire["name"], wire["native_coefficient_bytes"], wire["tight_coefficient_bytes"]) == (name, n, t),
          "wrong B263 polynomial frame geometry")
    header = wire["native_bytes"] - n
    check(header > 0 and wire["tight_with_native_headers_bytes"] == t + header and
          valid_hash(wire["sha256"]) and wire["sha256"] not in identities, "wrong B263 native wire envelope or identity")
    identities.add(wire["sha256"])


def audit_state(state, level, target, identities):
    energy = level == 0
    scale = Fraction(7*2**102, Q[1]) if energy else Fraction(2**51)
    meta = state["metadata"]
    check((meta["n"], meta["slots"], meta["level"], meta["degree"], meta["log_rows"], meta["log_cols"],
           meta["is_batched"], meta["is_ntt"], meta["is_montgomery"]) == (N, SLOTS, level, 1, 0, 11, True, True, False)
          and abs(parse_hex(meta["scale_hex"])-scale) <= scale*Fraction(1, 2**126), "wrong B263 state metadata")
    audit_wire(state["frame"], "rms_energy_coordinate" if energy else "real_residual", Q[:level+1], 2, identities)
    read = state["decoded"]
    check((read["level"], read["slots"]) == (level, SLOTS)
          and abs(read["log2_scale"]-math.log2(float(scale))) <= math.ulp(51.0)*2, "wrong B263 decode scale")
    words = base64.b64decode(read["slot_components_le"], validate=True)
    check(len(words) == SLOTS*16 and not read.get("failure"), "missing or failed B263 state")
    extrema = [math.inf, -math.inf, 0]
    maxima = [Fraction(0), Fraction(0)]
    for i, (x, y) in enumerate(struct.iter_unpack("<dd", words)):
        check(math.isfinite(x) and math.isfinite(y) and (not energy or -1 < x < 1), "nonfinite output or wrong energy chart")
        extrema = [min(extrema[0], x), max(extrema[1], x), max(extrema[2], abs(y))]
        q, f = i%32, i//32
        j = q if energy else 64*q+f
        for k in range(2):
            squared = (Fraction(x)-target[k][j])**2 + Fraction(y)**2
            maxima[k] = max(maxima[k], squared)
    errors = [math.sqrt(x) for x in maxima]
    check(all(x <= Fraction(1,2000)**2 for x in maxima), "B263 failed the independent complex gate")
    check(extrema == [read[x] for x in ("minimum_real", "maximum_real", "maximum_abs_imag")], "B263 wrong extrema")
    check(all(abs(x-read[f"max_complex_{k}_error"]) <= 8e-15 for x, k in zip(errors, ("exact_prepared", "model"), strict=True)),
          "B263 wrong complex error summary")
    return {"exact_prepared": errors[0], "model": errors[1], "maximum_abs_imag": extrema[2],
            "decoded_sha256": sha256(words).hexdigest()}


def audit_draw(d, p, radix, res, energy, identities):
    check(d["last_checkpoint"] == "complete" and d["passed"], "B263 draw did not complete")
    names = [f"head_pair_{j}_operand_{k}" for j in range(4) for k in range(2)] + ["merged_mean_skip"]
    for w, name in zip(d["request"], names, strict=True):
        audit_wire(w, name, Q, 2, identities)
    galois = lambda k: pow(5, k, 2*N)
    steps = [s for sh in SHIFTS for s in sh]
    check(d["key_access"] == {"galois": [2*N-1]+[galois(k) for k in steps], "relinearizations": 2},
          "B263 actual Galois or relin access changed")
    key_specs = [("relinearize", 1, 0, 2), ("conjugate", 1, 2*N-1, 1)]
    key_specs.extend((f"rotate_{k}", 0, galois(k), steps.count(k)) for k in sorted(set(steps)))
    for key, (name, level, g, uses) in zip(d["evaluation_keys"], key_specs, strict=True):
        primes = tuple(Q[:level+1]) + tuple(p)
        rows = sum(1 if not radix else ((q-1).bit_length()+radix-1)//radix for q in Q[:level+1])
        check((key["q_level"], key["p_level"], key["galois_element"], key["uses"], key["rows"]) ==
              (level, len(p)-1, g, uses, rows), "B263 key transcript differs")
        check(key["expanded_coefficient_bytes"] == 16*N*len(primes)*rows, "B263 incorrect expanded row count")
        audit_wire(key["seeded_wire"], name, primes, rows, identities)
    request = sum(w["native_bytes"] for w in d["request"])
    response = sum(d[k]["frame"]["native_bytes"] for k in ("residual", "energy"))
    key_bytes = sum(k["seeded_wire"]["native_bytes"] for k in d["evaluation_keys"])
    return {"draw": d["draw"], "residual": audit_state(d["residual"], 1, res, identities),
            "energy": audit_state(d["energy"], 0, energy, identities), "request": request, "response": response,
            "recurrent": request + response, "cold_with_evaluation_keys": request + response + key_bytes,
            "seeded_evaluation_keys": key_bytes,
            "expanded_key_coefficients": sum(k["expanded_coefficient_bytes"] for k in d["evaluation_keys"])}


def replay(raw=None, control=None, binary=None):
    fixture = fixture_bytes()
    b170 = (ROOT / "benchmarks/batch-170-residual-rms-fixture.json").read_bytes()
    check((sha256(fixture).hexdigest(), sha256(b170).hexdigest()) == (FIXTURE_SHA256, B170_SHA), "B263 fixtures changed")
    words, res, energy = exact_fixture(load(fixture), load(b170))
    result = {"integer_phase": finite_phases(), "exact_fixture_f46": words, "verified_fold_destinations": SLOTS}
    if raw is not None:
        data = raw.read_bytes()
        x = load(data)
        check((x["schema"], x["status"], x["timing_class"], tuple(x["q"]), x["ring_degree"], x["slots"], x["public_key_bytes"]) ==
              ("mollu/batch-263/paired-head-rms/v1", "complete", "accuracy_only", Q, N, SLOTS, 0)
              and x["passed_all_profiles"] and valid_hash(x["source_revision"], 40), "incomplete native B263 receipt")
        check(x["clear_f46_sha256"] == words and x["fixture_sha256"] == FIXTURE_SHA256 and x["b170_sha256"] == B170_SHA
              and x["driver_sha256"] == sha256(DRIVER.read_bytes()).hexdigest(), "B263 source or fixture binding")
        check(valid_hash(x["binary_sha256"]), "missing compiled B263 executable digest")
        if binary is not None:
            check(x["binary_sha256"] == sha256(binary.read_bytes()).hexdigest(), "wrong compiled B263 executable")
        check({p["name"]: (p["p"], p["digit_bits"]) for p in x["profiles"]} == PROFILE and set(x["draws"]) == set(PROFILE), "B263 profile roster changed")
        identities = set()
        result["native"] = {}
        for name, (p, radix) in PROFILE.items():
            check([d["draw"] for d in x["draws"][name]] == [0,1], "two independent draws required")
            result["native"][name] = [audit_draw(d, p, radix, res, energy, identities) for d in x["draws"][name]]
        baseline = replay_control(control, binary)
        result["native_b254_control"] = baseline
        check(baseline["compiled_source"] == x["source_revision"], "B263 control revision is not paired")
        result["native_raw_sha256"], result["compiled_source"] = sha256(data).hexdigest(), x["source_revision"]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path)
    parser.add_argument("--control", type=Path)
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    if bool(args.raw) != bool(args.control) or (args.binary and not args.raw):
        parser.error("supply both native receipts, with the compiled binary when available")
    print(json.dumps(replay(args.raw, args.control, args.binary), indent=2, sort_keys=True, allow_nan=False))
