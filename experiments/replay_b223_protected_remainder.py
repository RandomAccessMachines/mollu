"""Replay the exact public checks and native B223 stopping decision."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path

from experiments.execution_provenance import file_sha256, is_digest, require, strict_json
from experiments.protected_carrier_fixture import fixture


ROOT = Path(__file__).resolve().parents[1]
ARTIFACT = ROOT / "benchmarks/batch-223-protected-remainder"
SOURCE = "ef0ef3581ef277b21faedb2c13c00146235d8a02"
BINARY = "0cc592da6b84475d5c8e65497417fa20328f3748be53214c44f71d853eac5121"
Q, P, R = 87961108481, 4503599627763713, 2305843009211662337
N, T, H = 512, 193, 32


def load(suffix):
    return strict_json(ARTIFACT.with_name(ARTIFACT.name + suffix).read_bytes())


def center(value, modulus):
    return (value + modulus // 2) % modulus - modulus // 2


def expected_addresses():
    table = {(16 * j + i): word for j in range(32) for i, word in enumerate((1, j))}
    for r in range(64):
        sigma, ell = (table.get(16 * (r % 32) + i, 0) * (-1)**(r // 32) for i in range(2))
        require(sigma * ell + 16 * (1 - sigma) == r, "antiperiodic lookup/recomposition")
    return {"address_pairs": 64, "witness_p_body": 1, "witness_eta": 1,
            "witness_difference": 1, "witness_v": 0, "witness_k": 0, "witness_r": 32,
            "witness_delta_mod_t": pow(P, -1, T)}


def wire(record, name, size, seen):
    require(record["name"] == name and record["bytes"] == size and is_digest(record["sha256"])
            and record["sha256"] not in seen, f"unexpected or duplicate {name} serialization")
    seen.add(record["sha256"])
    return size


def key_bytes(donor, carry, seen):
    geometry = [("source_bgv_relin", 1573072), ("source_low_dense_to_sparse", 786624),
                ("source_trace_even", 524400), ("source_trace_outer", 524400)]
    geometry += [(f"source_project_{i}", 32840) for i in range(16)]
    geometry += [("qPR_binary_switch_rows", 687 * 2 * 24664), ("receiver_relin", 16480)]
    base = sum(wire(k, name, size, seen)
               for k, (name, size) in zip(donor["issued_b220_keys"], geometry, strict=True))
    signed = wire(carry["native_signed_selector_bank"], "signed_h32_qp_rgsw", 2 * N * 32960, seen)
    galois = [pow(5, 2**i, 2*N) for i in range(8)] + [2*N-1]
    trace = sum(wire(k, f"constant_trace_{g}", 16496, seen)
                for k, g in zip(carry["shared_two_trace_keys"], galois, strict=True))
    return dict(original_b220_union=base, signed_selectors=signed, shared_trace=trace,
                incremental=signed+trace, native_union=base+signed+trace)


def centered_weight_phase(record, name, degree, seen):
    arg = int(record["unwrapped_argument"])
    rep = center(arg, Q)
    wrap = (arg-rep)//Q
    require(record["centered_argument"] == rep and int(record["q_wrap_quotient"]) == wrap
            and record["observed_field_residue"] == rep % T, f"{name} integer/decode correspondence")
    wire(record["ciphertext"], name, 286 + (degree+1)*4112, seen)
    return {"argument": arg, "wrap": wrap, "residue": rep % T}


def complete_stage(record, name, ideal, seen):
    wire(record["ciphertext"], name, 8510, seen)
    arg = record["unwrapped_constant"]
    require(record["expected_constant"] == ideal and record["decoded_constant"] == arg % T == ideal % T
            and record["constant_q_wrap"] == record["field_mismatches"] == record["wrapped_coordinates"] == 0
            and abs(arg) <= record["maximum_abs_unwrapped_argument"] <= Q//2, f"{name} all-coordinate admission")
    return arg


def verify_raw(raw):
    public = fixture()
    donor, carry, w = (raw[k] for k in ("donor", "carry", "weighted"))
    require(raw["schema"] == "mollu/batch-223/protected-remainder/v1" and raw["source_revision"] == SOURCE
            and raw["binary_sha256"] == BINARY and raw["lattigo"] == "v6.2.0" and raw["go"] == "go1.25.2"
            and (raw["n"], raw["t"], raw["q"], raw["p"], raw["b220_aux"]) == (N, T, Q, P, R)
            and raw["key_draws"] == 1 and raw["target_weight"] == H
            and raw["error_distribution"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}
            and (raw["goos"], raw["goarch"], raw["gomaxprocs"], raw["gogc"], raw["gomemlimit"])
            == ("darwin", "arm64", 2, "100", "2500MiB") and raw["timing_class"] == "diagnostic_correctness",
            "source, worker, parameters and fixed experimental budget")
    public_sha = sha256((json.dumps(public, separators=(",", ":")) + "\n").encode()).hexdigest()
    require(raw["exact_reference"] == expected_addresses() and donor["b220_fixture_sha256"] == public_sha
            and donor["qk_fixture_sha256"] == public["qk_sha256"] and donor["value_fixture_sha256"] == public["value_sha256"]
            and donor["tokens"] == public["tokens"], "public chart and workload binding")
    lane = public["lanes"][0]
    address, coordinate = donor["actual_rounded_address"], donor["projected_phase_in_address_cells"]
    entry, = (c for c in lane["chart"] if c["address"] == address)
    require(lane["head"] == 0 and donor["exact_gap_f40"] == lane["gap_f40"]
            and donor["in_original_address_guard"] is entry["in_archived_guard"] is True
            and math.isfinite(coordinate) and abs(coordinate - lane["gap_f40"]/2**31) < 1
            and donor["canonical_chart_code"] == entry["codes"][0], "real donor protected address")
    difference, chart = lane["difference_f13"], center(entry["codes"][0], T)
    require(donor["value_difference_f13"] == difference and donor["binary_projected_dimension"] == 687
            and 0 < donor["binary_projected_support"] <= 229, "actual source secret profile and value fixture")

    seen = set()
    require(len(donor["independently_encrypted_qk"]) == 9, "nine actual Q/K ciphertexts")
    for item in donor["independently_encrypted_qk"]:
        wire(item, "encrypted_qk", 524622, seen)
    wire(donor["protected_f40_gap"], "protected_gap", 262462, seen)
    wire(donor["actual_chart_ciphertext"], "actual_chart_qp", 16718, seen)
    wire(donor["canonical_native_qp_value"], "canonical_value_qp", 16718, seen)
    keys = key_bytes(donor, carry, seen)
    require(donor["donor_carrier_external_products"] == 687*32 and carry["remainder_external_products"] == 2*N
            and carry["trace_galois_actions"] == 18 and carry["plaintext_ring_degree"] == 32,
            "physical native kernel geometry")

    z, v, k, r, eta = (carry[n] for n in ("lifted_integer_phase", "rounded_integer_phase", "center_carry",
                                         "remainder", "raw_chart_phase_error"))
    peak = int(donor["carrier_peak_abs_error"])
    chart_bound = peak * sum(abs(center(e["codes"][0], T)) for e in lane["chart"])
    defect = v*P-64*z
    require(0 <= peak <= P//2 and abs(eta) <= chart_bound < Q*P//2
            and carry["guarded_raw_eta"] is True and 6*abs(eta) <= P and z == P*k+eta
            and defect == carry["rounding_defect_pv_minus_64z"] and 2*abs(defect) <= (H+1)*P
            and abs(v-64*k) <= 27 and v+32 == 64*k+r and 0 <= r < 64
            and carry["torus_phase_hex"] == f"{r<<58:016x}" and is_digest(carry["torus_public_words_sha256"]),
            "guarded actual P phase and six-bit reduction")
    body = carry["centered_p_body"]
    require(abs(body) <= carry["max_abs_p_public_word"] <= P//2 and abs(z) <= (H+1)*(P//2)
            and carry["rounded_body"] == round(Fraction(64*body, P)), "P midpoint and nearest-even body")
    sigma, ell = (-1)**(r//32), (-1)**(r//32)*(r%32)
    rotor = complete_stage(carry["rotor_full_table"], "signed_rotor", sigma, seen)
    for i, value in enumerate((sigma, ell)):
        complete_stage(carry["projected_taps"][i], f"tap_{i}", value, seen)
    r_arg = complete_stage(carry["remainder_projection"], "composed_remainder", r, seen)
    require(carry["last_phase_stage"] == "exact_remainder", "remainder completion")

    wrong = w["wrong_high_weighting_control"]
    wire(w["original_high_tensor"], "original_bad_high_tensor", 286+3*8216, seen)
    wire(wrong["native_output"], "original_bad_weighting", 8510, seen)
    wire(w["fresh_canonical_high_gain"], "fresh_canonical_chart", 16718, seen)
    expected, shift = chart*difference % T, (eta*difference*pow(P, -1, T)) % T
    base = int(wrong["decoder_argument_before_centering"])
    old_before = base - T*wrong["relin_residual"]
    require(wrong["encrypted_value"]["sha256"] == donor["canonical_native_qp_value"]["sha256"]
            and wrong["encrypted_value"]["bytes"] == 16718 and int(wrong["raw_chart_error_at_constant"]) == eta
            and wrong["field"] == T and wrong["channel"] == 0 and wrong["ideal_term"] == chart*difference
            and wrong["expected_residue"] == expected and wrong["quotient_coordinate_checks"] == 3*N
            and int(wrong["decoder_correction"]) % T == wrong["correction_mod_field"] == shift != 0
            and not wrong["decoder_q_wrap"] and abs(old_before) <= Q//2 and abs(base) <= Q//2
            and wrong["before_relin_residue"] == old_before % T == (expected+shift) % T
            and wrong["observed_residue"] == base % T == (expected+shift) % T,
            "original B220 mismatch before and after relin without q wrap")
    clean = [centered_weight_phase(w[f"fresh_canonical_{s}_relin"], f"fresh_canonical_{s}_relin", deg, seen)
             for s, deg in (("before", 2), ("after", 1))]
    require(all(x["wrap"] == 0 and x["residue"] == expected for x in clean)
            and w["fresh_canonical_exact_quotients"] == 3*N, "canonical weighted control")

    m, inv = center(pow(P, -1, T), T), center(pow(64, -1, T), T)
    recode = w["multiplied_recode_argument_at_zero"]
    require(w["centered_inverse_p_mod_t"] == m and w["centered_inverse_64_mod_t"] == inv
            and recode == w["affine_public_argument_at_zero"] + inv*r_arg and recode % T == (m*eta) % T
            and abs(recode) <= w["dense_recode_maximum_abs_argument"]
            and w["affine_and_remainder_phase_checks"] == w["retained_q_value_phase_checks"] == N,
            "exact dense affine-plus-remainder recode")
    wire(w["same_value_at_q"], "original_qp_value_restricted_to_q", 8510, seen)
    constant, ambient = (int(w[k]) for k in ("correction_constant_contribution", "correction_negacyclic_off_constant_contribution"))
    actual_d, extra = divmod(constant, recode)
    require(extra == 0 and (actual_d-difference) % T == ambient % T == 0
            and abs(actual_d-difference) <= T*w["value_noise_maximum"] <= T*19,
            "exact constant term and ambient t-multiple")
    corr = centered_weight_phase(w["correction_tensor"], "paid_weighted_correction", 2, seen)
    corrected = centered_weight_phase(w["corrected_before_relin"], "corrected_before_relin", 2, seen)
    require(corr["argument"] == constant+ambient and corr["argument"] % T == shift
            and corrected["argument"] == old_before-corr["argument"] and corrected["argument"] % T == expected
            and corrected["wrap"] != 0 and corrected["residue"] != expected, "real controlled correction failure")
    require(raw["execution_ok"] is False and raw["last_stage"] == "corrected_weighting"
            and w["last_stage"] == "paid_weighted_correction" and w["corrected_relin_error"] == 0
            and w["corrected_after_relin"]["ciphertext"]["bytes"] == 0
            and not w["corrected_after_relin"]["unwrapped_argument"], "stop before candidate relin")
    for series, lengths in ((donor["ingress_carrier_filter_diagnostic_cpu_ns"], 3),
                            (carry["setup_rotor_taps_compose_diagnostic_cpu_ns"], 4),
                            (w["original_canonical_correction_relin_diagnostic_cpu_ns"], 4)):
        require(len(series) == lengths and all(type(d) is int and d >= 0 for d in series), "recorded diagnostic CPU brackets")

    return {"decision": "guarded_remainder_passes_weighted_correction_wraps", "independent_key_draws": 1,
            "timing_eligible": False, "source_revision": SOURCE, "fixture_sha256": public_sha,
            "native_remainder": {"actual_address": address, "z": z, "v": v, "carry": k, "r": r, "eta": eta,
                                 "rotor_constant_argument": rotor, "remainder_constant_argument": r_arg,
                                 "remainder_peak_argument": carry["remainder_projection"]["maximum_abs_unwrapped_argument"],
                                 "retained_field_coefficient_checks": 4*N},
            "weighted": {"expected": expected, "original": wrong["observed_residue"], "canonical": clean[-1],
                         "correction": corr, "corrected_before_relin": corrected, "corrected_relin_executed": False,
                         "constant_term": constant, "ambient_term": ambient, "actual_value_argument_at_zero": actual_d,
                         "recode_argument_at_zero": recode},
            "evaluation_key_serialized_bytes": keys,
            "source_model": {"donor_external_products": 687*32, "donor_limb_transforms_in_external_products": 687*32*12,
                             "additional_signed_external_products": 2*N,
                             "additional_limb_transforms_in_signed_external_products": 2*N*10,
                             "additional_projected_taps_galois_actions": 18,
                             "additional_limb_transforms_in_trace_and_compose_relin": 19*7,
                             "additional_q_tensor_products_completed": 2},
            "diagnostic_ns": {"carrier": donor["ingress_carrier_filter_diagnostic_cpu_ns"][1],
                              "signed_rotor": carry["setup_rotor_taps_compose_diagnostic_cpu_ns"][1]}}


def replay():
    sources = load("-source.json")
    files = sources["files_sha256"]
    require(sources["schema"] == "mollu/batch-223/darwin-arm64-build-sources/v1"
            and sources["source_revision"] == SOURCE and len(files) == 134
            and {"go.mod", "go.sum", "stories_b223_remainder_test.go", "stories_b223_donor_test.go",
                 "stories_b223_weighted_correction_test.go"} <= files.keys(), "compiled source inventory")
    for f, digest in files.items():
        require(Path(f).name == f and file_sha256(ROOT / "experiments/quantized" / f) == digest, f"changed compiled source {f}")
    log = ARTIFACT.with_suffix(".log").read_text()
    require("--- PASS: TestBatch223SignedTable" in log
            and "paid correction wraps or does not recover the intended field residue before relin" in log
            and "--- FAIL: TestBatch223ProtectedRemainder" in log and log.endswith("\nFAIL\n"), "observed stopping stage")
    return verify_raw(load("-raw.json"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = replay()
    if args.verify:
        require(result == load("-replay.json"), "B223 exact archive changed")
    else:
        print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
