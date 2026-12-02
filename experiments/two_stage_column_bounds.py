"""Replay exact BGV phase envelopes for the Batch 047 raw-pixel columns."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import factorial, prod
from pathlib import Path

from experiments.centered_digits import ROOT
from experiments.rns_joint import is_prime
from experiments.two_stage_joint_basis import DEFAULT_RECEIPT as JOINT, load_model, verify as verify_joint


PILOT = ROOT / "benchmarks/batch-047-columns-pilot-m1max.json"
FIXTURE = ROOT / "benchmarks/batch-047-columns-fixture.json"
RECEIPT = ROOT / "benchmarks/batch-047-column-bounds.json"
SCHEMA = "mollu/batch-047/raw-column-phase-bounds/v1"
RING_DEGREE = 8192
ERROR_BOUND = 19
OUTPUT_DEGREE = 4
FOURIER_THRESHOLD = 800
TAIL_BITS = 40


def centered(value, modulus):
    return (value + modulus // 2) % modulus - modulus // 2


def row_bounds(layer, centers, linear_bounds, square_bounds, n, t, square_key):
    output = []
    for bias, center, linear, square in zip(layer["bias"], centers, layer["linear"], layer[square_key], strict=True):
        if any(weight != centered(weight, t) for weight in square):
            raise ValueError("quadratic multiplier is outside the assumed centered range")
        first = sum(abs(centered(w, t)) * b for w, b in zip(linear, linear_bounds, strict=True))
        second = sum(abs(w) * n * b**2 for w, b in zip(square, square_bounds, strict=True))
        output.append(abs(centered(bias - center, t)) + first + second)
    return output


def rounded_prefix_bounds(q, t, output_bound, power_l1, drop):
    scale = 1
    prefixes = []
    for level in range(len(q) - 1, len(q) - drop - 2, -1):
        if prefixes:
            removed = q[level + 1]
            remainder_bound = (removed - 1) // 2
            output_bound = (output_bound + t * remainder_bound * sum(power_l1)) // removed
            scale = scale * pow(removed, -1, t) % t
        modulus = prod(q[: level + 1])
        slack = modulus - (2 * output_bound + 1)
        prefixes.append({"level": level, "q_prefix_product": modulus, "phase_abs_max": output_bound,
                         "excess_modulus_over_signed_window": slack, "scale_mod_t": scale,
                         "signed_window_sufficient": slack >= 0})
    return {"prefixes": prefixes, "sufficient_at_every_prefix": all(x["signed_window_sufficient"] for x in prefixes)}


def check_moduli(q, p, n, t):
    if p or len(q) < 2 or len(q) != len(set(q)) or t in q:
        raise ValueError("expected a keyless Q basis with distinct primes away from T")
    if any(type(prime) is not int or prime >= 1 << 61 or prime % (4 * n) != 1 or not is_prime(prime) for prime in q):
        raise ValueError("unsupported prime or invalid common BGV and real CKKS prime geometry")


def observed_profiles(pilot, n, t, fixture_hash, model_hash):
    if (pilot["schema"], pilot["cohort"], pilot["fixture_sha256"], pilot["model_sha256"]) != (
        "mollu/batch-047/columns/v1", "pilot", fixture_hash, model_hash
    ):
        raise ValueError("pilot is incompatible with the frozen model or fixture")
    profiles = {}
    for row in pilot["observations"]:
        check_moduli(row["q"], row["p"], n, t)
        if (row["degree"], row["slots"], row["t"], row["hidden_drop"], row["output_degree"],
            row["input_ciphertexts"], row["output_ciphertexts"], row["evaluation_bank_bytes"]) not in {
            (n, n, t, 0, OUTPUT_DEGREE, 64, 10, 0), (n, n, None, 0, OUTPUT_DEGREE, 64, 10, 0)
        }:
            raise ValueError("pilot ran a different keyless raw column circuit")
        if row["output_level"] != len(row["q"]) - 1 - row["output_drop"] or row["output_level"] < 0:
            raise ValueError("pilot output prefix and drop count disagree")
        if row["t"] is not None and row["input_log_scale"] != 0:
            raise ValueError("the BGV envelope assumes initial scale one")
        if row["queries"] != 512 or len(row["observations"]) != 1:
            raise ValueError("pilot width or observation count changed")
        gate = all(s["passed"] for s in [row["warmup"], *row["observations"]])
        if gate != row["accuracy_gate"]:
            raise ValueError("pilot gate disagrees with its warmup or samples")
        name = row["profile"]
        shape = {"q": row["q"], "p": row["p"], "t": row["t"], "output_drop": row["output_drop"]}
        stored, gates = profiles.setdefault(name, (shape, {}))
        if stored != shape or row["key_block"] in gates:
            raise ValueError("pilot profile geometry differs over its key blocks")
        gates[row["key_block"]] = gate
    if any(set(gates) != {0, 1} for _, gates in profiles.values()):
        raise ValueError("expected two independent pilot key blocks per profile")
    return {name: shape | {"sampled_pilot_gate": all(gates.values())} for name, (shape, gates) in profiles.items()}


def two_prime_suffix(n, q0):
    # Pick the greatest two distinct primes below 2^41 in the shared NTT class.
    suffix = []
    for prime in range((1 << 41) - 4 * n + 1, 1, -4 * n):
        if is_prime(prime):
            suffix.append(prime)
            if len(suffix) == 2:
                return [q0, *suffix]
    raise ValueError("insufficient prospective primes")


def replay(pilot_content):
    n = RING_DEGREE
    base, source = load_model()
    joint_content = JOINT.read_bytes()
    joint = json.loads(joint_content)
    verify_joint(joint, base, source)
    t = joint["envelope"]["plaintext_modulus"]
    if t % (2 * n) != 1 or not is_prime(t):
        raise ValueError("the joint output modulus must split the entire message ring")

    input_bound = (t - 1) // 2 + t * ERROR_BOUND
    first = base["model"]["first"]
    hidden = row_bounds(first, first["centers"], [input_bound] * 64, [2 * input_bound] * 64, n, t, "edge")
    output = row_bounds(joint["head"], joint["envelope"]["centers"], hidden, hidden, n, t, "square")

    worst_power_l1 = [n**j for j in range(OUTPUT_DEGREE + 1)]
    tail_power_l1 = [1] + [n * FOURIER_THRESHOLD**j for j in range(OUTPUT_DEGREE)]
    exponent = Fraction(FOURIER_THRESHOLD**2, 2 * n)
    log_two_upper = Fraction(7, 10)
    exp_log_two_lower = sum(log_two_upper**k / factorial(k) for k in range(4))
    root_factor_log_two = (4 * n - 1).bit_length()
    if exp_log_two_lower <= 2 or exponent <= (TAIL_BITS + root_factor_log_two) * log_two_upper:
        raise ValueError("the key-tail bound does not reach the stated probability")

    fixture_hash = sha256(FIXTURE.read_bytes()).hexdigest()
    profiles = observed_profiles(json.loads(pilot_content), n, t, fixture_hash, source["file_sha256"])
    exact = {}
    for name, profile in sorted(profiles.items()):
        if profile["t"] is not None:
            q, drop = profile["q"], profile["output_drop"]
            exact[name] = profile | {"bounded_secret": rounded_prefix_bounds(q, t, max(output), worst_power_l1, drop),
                                     "conditional_key_tail": rounded_prefix_bounds(q, t, max(output), tail_power_l1, drop)}
    common = []
    for name, bgv in exact.items():
        for other, ci in sorted(profiles.items()):
            if ci["t"] is None and all(bgv[k] == ci[k] for k in ("q", "p", "output_drop")):
                common.append({"bgv": name, "ci_ckks": other, "q": bgv["q"], "p": bgv["p"],
                               "output_drop": bgv["output_drop"], "both_sampled_pilot_gates":
                               bgv["sampled_pilot_gate"] and ci["sampled_pilot_gate"]})

    q0 = profiles["ci-144-s30-drop-two"]["q"][0]
    proposal = two_prime_suffix(n, q0)
    check_moduli(proposal, [], n, t)
    return {
        "schema": SCHEMA, "source": {"model_file_sha256": source["file_sha256"],
                                      "joint_file_sha256": sha256(joint_content).hexdigest(),
                                      "fixture_file_sha256": fixture_hash, "pilot_file_sha256": sha256(pilot_content).hexdigest()},
        "ring_degree": n, "plaintext_prime": t, "coefficient_error_bound": ERROR_BOUND,
        "input_abs_max": input_bound, "difference_abs_max": 2 * input_bound,
        "hidden_abs_max_by_coordinate": hidden, "final_abs_max_by_transformed_coordinate": output,
        "initial_required_odd_modulus": 2 * max(output) + 1,
        "secret_power_l1": {"bounded_secret": worst_power_l1, "key_tail": tail_power_l1},
        "key_tail": {"exception_probability_upper_bound": f"2^-{TAIL_BITS}", "fourier_threshold": FOURIER_THRESHOLD,
                     "negacyclic_root_factor": 4 * n, "hoeffding_exponent": str(exponent),
                     "ln_two_upper": str(log_two_upper), "exp_series_partial_sum": str(exp_log_two_lower),
                     "event_scope": "one sampled secret and all evaluations under that secret",
                     "assumptions": "independent centered real coefficients in [-1,1]"},
        "pilot_bgv_profiles": exact, "pilot_same_q_p_and_drop_pairs": common,
        "prospective_two_terminal_drops": {
            "execution_status": "analytical profile with checked primes", "q": proposal, "p": [],
            "q0_source": "same public q0 as pilot ci-144-s30-drop-two", "output_drop": 2,
            "bounded_secret": rounded_prefix_bounds(proposal, t, max(output), worst_power_l1, 2),
            "conditional_key_tail": rounded_prefix_bounds(proposal, t, max(output), tail_power_l1, 2),
        },
        "scope": ["Centered input lift M plus T times integer error with coefficient magnitude at most 19.",
                  "The standard tensor multiplies the secret-polynomial product by T. Public raw pixels and server differences use scale one.",
                  "At a terminal rounded drop, each ciphertext component subtracts its signed q residue before division by q.",
                  "The integer prefix check uses a sufficient centered window. Failure of the check leaves correctness unresolved.",
                  "The bounded-secret result uses coefficients of magnitude at most one. The key-tail result additionally assumes independence and mean zero.",
                  "These calculations assume the declared arithmetic and sampler contracts. They leave backend refinement, CKKS error and security open."],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path, default=PILOT)
    parser.add_argument("--generate", action="store_true", help="write the exact replay to standard output")
    parser.add_argument("--verify", type=Path, default=RECEIPT)
    args = parser.parse_args()
    computed = replay(args.pilot.read_bytes())
    if args.generate:
        print(json.dumps(computed, indent=2, sort_keys=True))
    else:
        if computed != json.loads(args.verify.read_bytes()):
            raise ValueError("column phase bound replay differs from the archived receipt")
        print("Batch 047 column phase bounds, prime binding and key-tail enclosure passed")


if __name__ == "__main__":
    main()
