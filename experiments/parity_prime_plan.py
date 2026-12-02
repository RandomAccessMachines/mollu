"""Choose the exact Batch 034 NTT and scale congruence primes."""

from pathlib import Path
import argparse
import json

from experiments.bgv_attention import is_prime
from experiments.execution_provenance import strict_json


ROOT = Path(__file__).resolve().parents[1]


def choose_primes(n, t, scale_residue, count, excluded=()):
    modulus = 2*n*t
    residue = 1 + 2*n*((scale_residue-1)*pow(2*n, -1, t) % t)
    top = 2**38 - 1
    candidate = top - (top-residue) % modulus
    drops = []
    for q in range(candidate, 2**37, -modulus):
        if q not in excluded and is_prime(q):
            drops.append(q)
        if len(drops) == count:
            return drops
    raise ValueError("insufficient fixed-budget primes")


def plan():
    measured = strict_json((ROOT / "benchmarks/batch-033-parity-cpu-macos-arm64.json").read_bytes())
    n, t = measured["n"], 65537
    drops = choose_primes(n, t, 2, 3)
    return {
        "n": n, "t": t, "q": [measured["q"][0], *drops], "p": measured["p"],
        "drop_prime_ntt_class": 1, "drop_prime_scale_class": 2,
    }


def hybrid_plan():
    standard = plan()
    n, t, q = standard["n"], standard["t"], standard["q"]
    residue = -pow(q[0]*q[2], -1, t) % t
    q[1], = choose_primes(n, t, residue, 1, (*q, *standard["p"]))
    return {"n": n, "t": t, "q": q, "p": standard["p"], "invariant_level": 2,
            "invariant_level_q_mod_t": q[0]*q[1]*q[2] % t, "changed_prime_class": residue}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hybrid", action="store_true")
    args = parser.parse_args()
    print(json.dumps(hybrid_plan() if args.hybrid else plan(), indent=2, sort_keys=True))
