"""Check the frozen native B221 fields, exact CRT release and paid material."""

from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path

from experiments.b221_split_residual_preflight import FIELDS, N, PANEL, preflight_bytes
from experiments.execution_provenance import file_sha256, is_digest, require, strict_json
from experiments.replay_b219_small_field_receiver import BENCH, ROOT, expectations, wire, words
from experiments.stories_b219_small_field_receiver import MODULI, fixture_bytes, numerators


RAW = BENCH / "batch-221-split-residual-raw.json"
LOG = BENCH / "batch-221-split-residual.log"
PREFLIGHT = BENCH / "batch-221-split-residual-preflight.json"
CONTROL = BENCH / "batch-219-small-field-receiver-raw.json"
CONTROL_SHA = "e1a90c0c57818e8488f9af4c5afa747639d961dfc37b8bdf47b8cfc0bda0772c"


def verify_readout(read, expected, plaintext_degree, peaks):
    reply, coefficient = expected
    require(read["unsigned_ambient_words"] == N and read["signed_prefix_words"] == plaintext_degree
            and read["selected_beyond_ring_t"] == sum(512*(i//64)+8*(i%64)+7 >= plaintext_degree for i in range(PANEL*64))
            and read["wrapped_selected_arguments"] == 0 and 0 <= read["max_abs_unwrapped_decoder_argument"] <= MODULI["q"]//2
            and read["ordered_queries_sha256"] == reply and read["selected_coefficients_sha256"] == coefficient,
            "native ambient decoder, phase capacity or exact selected readout changed")
    peaks["decoder_argument"] = max(peaks["decoder_argument"], read["max_abs_unwrapped_decoder_argument"])


def replay(raw):
    fixture = fixture_bytes()
    public = strict_json(fixture)
    checked = preflight_bytes()
    guard = strict_json(checked)
    profile = {"name": "three_relaxed", "n": N, "panel": PANEL, "fields": list(FIELDS)}
    require(raw["schema"] == "mollu/batch-221/split-residual-native/v1" and raw["status"] == "native_projection_and_residual_pass"
            and raw["profile"] == profile and raw["fixture_sha256"] == sha256(fixture).hexdigest()
            and raw["preflight_sha256"] == sha256(checked).hexdigest() and checked == PREFLIGHT.read_bytes()
            and all(raw[k] == v for k, v in MODULI.items()) and raw["signed_secret_weight"] == 32
            and raw["gaussian_sigma"] == 3.2 and raw["gaussian_bound"] == 19.2 and raw["lattigo"] == "v6.2.0"
            and is_digest(raw["source_revision"], 40) and is_digest(raw["binary_sha256"]), "native, guarded or public input binding")
    require(file_sha256(CONTROL) == CONTROL_SHA and LOG.read_text().endswith("\nPASS\n"), "native Go or B219 control binding")
    control = strict_json(CONTROL.read_bytes())["profiles"][0]
    require(control["profile"]["name"] == "four_full", "missing qualifying four-field control")
    for name, sha in raw["source_sha256"].items():
        require(Path(name).name == name and file_sha256(ROOT / "experiments/quantized" / name) == sha, "native source changed")
    require("stories_b221_split_residual_test.go" in raw["source_sha256"], "missing B221 executing source")

    run = raw["draw"]
    expected_crt = [words(v) for v in zip(*(case for row in public["rows"] for case in numerators(row)), strict=True)]
    require(run["index"] == 0 and run["secret_positive_count"] >= 0 and run["secret_negative_count"] >= 0
            and run["secret_positive_count"] + run["secret_negative_count"] == 32
            and run["weighted_crt_features"] == run["exact_residual_crt_features"] == 2048
            and run["signed_crt_query_major_sha256"] == expected_crt and run["residual_centered_crt_aliases"] == []
            and all(d["signed_crt_query_major_sha256"] == expected_crt for d in control["draws"]), "exact CRT and successor output")
    for field, preflight in (("max_absolute_projection_error", "largest_exact_projection_error"),
                             ("max_absolute_residual_error", "largest_exact_residual_error")):
        require(math.isfinite(run[field]) and run[field] <= 5e-4
                and abs(run[field] - float(Fraction(public["preflight"][preflight]))) < 2e-15, "matched exact model error")
    key = run["realized_shared_relin_key"]
    seen = set()
    wire(key, "relinearization", 32*N+96, seen)
    require(all(d["realized_shared_relin_key"]["sha256"] != key["sha256"] for d in control["draws"]), "shared a key across different rings")
    require([(r["panel_start"], r["field"]) for r in run["field_runs"]] == [(s, f) for s in (0, 16) for f in FIELDS], "field order")

    payloads, peaks = Counter(), Counter()
    quotient_checks = phase_pairs = ambient_checks = skip_checks = 0
    for row in run["field_runs"]:
        f, start = row["field"], row["panel_start"]
        degree = ((f-1) & (1-f))//2
        roots, expected = expectations(public["rows"][start:start+PANEL], f)
        require(row["plaintext_ring_degree"] == degree and row["roots"] == roots
                and row["relin_sha256"] == key["sha256"]
                and [c["channel"] for c in row["fragments"]] == ["high", "fine"], "same actual per-field native material")
        payloads["prepared_qp_request"] += wire(row["same_realized_value_both_channels"], "value_qp", 32*N+334, seen)
        payloads["prepared_qp_request"] += wire(row["high_mean"], "mean_qp", 32*N+334, seen)
        payloads["encrypted_skip_request"] += wire(row["encrypted_skip_input"], "skip_q", 16*N+318, seen)
        for name in ("value_native_error_peak", "mean_native_error_peak", "skip_native_error_peak"):
            require(0 <= row[name] <= 19, "unexpected native input error")
            peaks[name] = max(peaks[name], row[name])
        for ch, c in enumerate(row["fragments"]):
            payloads["prepared_qp_request"] += wire(c["gain"], "gain_qp", 32*N+334, seen)
            wire(c["degree_two_tensor"], "qp_tensor", 48*N+358, seen)
            wire(c["degree_two_lowered"], "q_lowered", 24*N+334, seen)
            payloads["factored_reply"] += wire(c["degree_one_result"], "q_result", 16*N+318, seen)
            require(c["exact_quotient_coordinates"] == 3*N and c["pre_and_post_mod_down_phase_pairs"] == PANEL*64
                    and c["skip_phase_coordinates"] == (0 if ch else PANEL*64) and 0 <= c["gain_native_error_peak"] <= 19,
                    "missing exact phase evidence")
            for name in ("gain_native_error_peak", "post_product_local_error_peak", "relin_error_peak"):
                require(type(c[name]) is int and c[name] >= 0, "invalid sampled error")
                peaks[name] = max(peaks[name], c[name])
            quotient_checks += 3*N
            phase_pairs += PANEL*64
            verify_readout(c["before_relin"], expected[ch], degree, peaks)
            verify_readout(c["after_relin"], expected[ch], degree, peaks)
            ambient_checks += 2*N
            if ch == 0:
                wire(c["successor_result"], "q_skip_added", 16*N+318, seen)
                verify_readout(c["after_skip"], expected[2], degree, peaks)
                ambient_checks += N
                skip_checks += PANEL*64
            else:
                require("after_skip" not in c and c["successor_result"]["bytes"] == 0, "mutated the fine channel")

    size = key["bytes"]
    return {"decision": raw["status"], "n": N, "field_count": len(FIELDS), "panels": 2,
            "independent_key_draws": 1, "projected_and_residual_crt_features_each": 2048,
            "signed_crt_guard_margin": guard["centered_crt_margin"], "observed_phase_peaks": dict(peaks),
            "projection_error": run["max_absolute_projection_error"], "residual_error": run["max_absolute_residual_error"],
            "exact_component_quotients": quotient_checks, "selected_phase_pairs": phase_pairs,
            "selected_encrypted_skip_phases": skip_checks, "unsigned_ambient_words": ambient_checks,
            "key_bytes": {"actual_common_key": size, "separate_per_field_forecast": 3*size, "separate_per_panel_forecast": 2*size,
                          "separate_per_field_and_panel_forecast": 6*size,
                          "b219_four_field_own_realized_key": control["draws"][0]["realized_shared_relin_key"]["bytes"]},
            "actual_wire_bytes": dict(payloads), "modeled_limb_transforms": 12*13,
            "b219_control_scope": "Same public projection and residual at N16384 on its own two key draws"}


if __name__ == "__main__":
    print(json.dumps(replay(strict_json(RAW.read_bytes())), indent=2, sort_keys=True, allow_nan=False))
