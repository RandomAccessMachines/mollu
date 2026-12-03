"""Recheck B172 scale identities, bootstrap key geometry, and failing gates."""

from fractions import Fraction
from hashlib import sha256
import json
from math import prod
from pathlib import Path

from experiments.replay_shared_rms import rms_source_path


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
Q0 = 87961108481
SCALE = 1 << 34
QHAT = 1 << 36
RATIO = 8
EVAL_SCALE = 1 << 40


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(filename):
    row = json.loads((BENCH / filename).read_bytes(), parse_constant=lambda word: require(False, word))
    require(row["fixture_sha256"] == digest(BENCH / "batch-170-residual-rms-fixture.json")
            and row["protocol_sha256"] == digest(ROOT / "research/batches/172-refresh-continuation-spec.md")
            and row["unchanged_during_execution"] and row["timing_eligibility"] == "diagnostic"
            and row["input_scale_power"] == row["output_scale_power"] == 34, "fixture and protocol binding")
    for name, sha in row["source_sha256"].items():
        require(digest(rms_source_path(name)) == sha, f"changed native source {name}")
    return row


def priced(profile):
    n = 1 << profile["log_n"]
    q, p = profile["q"], profile["p"]
    top = len(q) - 1
    require(q[0] == Q0 and p == [4503599627763713] and len(set(q+p)) == len(q+p)
            and all(x % (2*n) == 1 for x in q+p) and int(profile["qp_product"]) == prod(q+p),
            "exact ordered basis")
    caps = [k["q_level"] for k in profile["galois_caps"].values()]
    require(all(0 <= level <= top for level in caps)
            and profile["cts_q_level"] == top and profile["sparse_to_dense_q_cap"] == top
            and profile["dense_to_sparse_q_cap"] == 0 and profile["output_q_level"] == 6,
            "cap or output geometry")
    levels = caps + [0, top, profile["relin_q_cap"]]
    bytes = sum(16*n*(l+1)*(l+2) for l in levels)
    require(bytes == profile["coefficient_key_bytes"], "coefficient representation")
    return {"log2_qp": profile["log2_qp"], "galois_keys": len(caps), "coefficient_key_bytes": bytes}


def main():
    screen = load("batch-172-rms-refresh-screen.json")
    native = load("batch-172-rms-refresh-native-failure.json")
    require(screen["mode"] == "screen" and native["mode"] == "native"
            and screen["binary_sha256"] == native["binary_sha256"]
            and screen["profiles"] == native["profiles"] and screen["selected_index"] == native["selected_index"] == 2
            and native["disposition"] == "native executed" and not native["native_pass"], "paired evidence binding")

    factor = (Q0 + RATIO*SCALE//2) // (RATIO*SCALE)
    m = EVAL_SCALE // (RATIO*SCALE*factor)
    default_period = Fraction(QHAT, RATIO*SCALE*factor)
    cts = 1 / default_period
    stc = 1 / cts
    require(factor == native["scale_down_multiplier"] == 1 and native["mod_up_multiplier"] == m == 8
            and EVAL_SCALE == m*RATIO*SCALE*factor and native["cts_correction"] == cts == 2
            and native["stc_correction"] == stc == Fraction(1, 2)
            and Fraction(Q0, 256*SCALE) < Fraction(1, 2), "exact ScaleDown, period and amplitude identities")
    require(Fraction(m, EVAL_SCALE) * cts / Fraction(Q0, QHAT) == Fraction(1, Q0)
            and RATIO * stc * SCALE / QHAT == 1, "wrap and linear response")

    profiles = []
    for i, row in enumerate(native["profiles"]):
        max_bound = max(s["summed_slot_error_estimate"] for s in row["cohorts"].values())
        require(row["passes_selection"] == (max_bound <= 5e-4) == (i == 2)
                and all(s["uncorrected_odd_carry_single_coefficient_error"] > 0.01 for s in row["cohorts"].values()),
                "scalar classification")
        profiles.append(priced(row["price"]) | {"max_scalar_screen_slot_estimate": max_bound})

    observations = {}
    for group in ("warmup", "packet"):
        case = native[group]
        require(case["input_unchanged"] and not case["pass"] and case["stages"]["stc"]["level"] == 6
                and case["stages"]["stc"]["log2_scale"] == 34 and "initial Q/Scale" in case["ratio_256_scale_down_failure"]
                and case["normalized_cts_max_principal_radius"] < 1/256
                and 0 < case["normalized_cts_odd_carry_count"] < 16384
                and case["normalized_cts_max_integer_part"] < 18
                and case["max_occupied_model_component_error"] < 2e-3
                and case["max_added_complex_error"] > 1e-3
                and case["max_guard_magnitude"] > 5e-4
                and case["failure"].startswith("output accuracy:"), f"native failure evidence {group}")
        observations[group] = {key: case[key] for key in ("max_added_complex_error", "max_occupied_model_component_error",
            "max_guard_magnitude", "normalized_cts_max_principal_radius", "eval_mod_max_complex_error_to_exported_polynomial", "CPU")}
    print(json.dumps({"schema": "mollu/batch-172/rms-refresh-replay/v1", "native_pass": False,
                      "frozen_native_sha256": digest(BENCH / "batch-172-rms-refresh-native-failure.json"),
                      "n16384_profiles": profiles,
                      "n32768_modeled_prices": [priced(row) for row in native["n32768_modeled_prices"]],
                      "native": observations, "key_bank_bytes": native["serialized_refresh_bank"]["bytes"],
                      "worker_peak_rss_bytes": native["whole_worker_peak_rss_bytes"]}, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
