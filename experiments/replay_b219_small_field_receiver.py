"""Replay the exact B219 packing, trusted native stages, and deployment prices."""

from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from experiments.execution_provenance import file_sha256, is_digest, require, strict_json
from experiments.query_crt_head_fold import interpolation, lift, query_roots
from experiments.stories_b219_small_field_receiver import MODULI, PROFILES, fixture_bytes, numerators


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
RAW = BENCH / "batch-219-small-field-receiver-raw.json"
LOG = BENCH / "batch-219-small-field-receiver.log"
DRIVERS = {"stories_b219_small_field_native_test.go", "stories_b219_small_field_receiver_test.go"}
RING_T = {193: 32, 257: 128, 449: 32, 577: 32, 1153: 64, 1217: 32, 1601: 32}


def words(values):
    return sha256(b"".join(struct.pack("<q", v) for v in values)).hexdigest()


def wire(receipt, name, size, seen):
    require(receipt["name"] == name and receipt["bytes"] == size and is_digest(receipt["sha256"])
            and receipt["sha256"] not in seen, f"{name} fresh wire and length")
    seen.add(receipt["sha256"])
    return size


def expectations(rows, field):
    b = len(rows)
    roots = query_roots(field, b)
    inv = interpolation(roots, field)
    values = list(zip(*(case for row in rows for case in numerators(row)), strict=True))
    digests = []
    for channel in values:
        coefficients = [lift(channel[f::64], inv, field) for f in range(64)]
        digests.append((words(x % field for x in channel),
                        words(coefficients[f][i] % field for i in range(b) for f in range(64))))
    return roots, digests


def readout(raw, expected, field, n, b, peaks):
    ambient, r = n, RING_T[field]
    reply, selected = expected
    require(raw["unsigned_ambient_words"] == ambient and raw["signed_prefix_words"] == r
            and raw["selected_beyond_ring_t"] == sum(512*(i//64)+8*(i%64)+7 >= r for i in range(b*64))
            and raw["wrapped_selected_arguments"] == 0 and 0 <= raw["max_abs_unwrapped_decoder_argument"] <= MODULI["q"]//2
            and raw["ordered_queries_sha256"] == reply and raw["selected_coefficients_sha256"] == selected,
            f"field {field} independent ambient extent, phase capacity or ordered roots")
    peaks["decoder_argument"] = max(peaks["decoder_argument"], raw["max_abs_unwrapped_decoder_argument"])


def ref_values(public, profile):
    product = math.prod(profile["fields"])
    half = (product-1)//2
    vals = list(zip(*(case for row in public["rows"] for case in numerators(row)), strict=True))
    values = (*vals[:2], tuple((x+half) % product-half for x in vals[2]))
    aliases = public["preflight"]["three_split_aliases"] if profile["panel"] == 16 else []
    maximum = [Fraction(0), Fraction(0)]
    for i, (h, l, s) in enumerate(zip(*values, strict=True)):
        row, f = public["rows"][i//64], i % 64
        target = Fraction(row["projection_target"][f])
        maximum[0] = max(maximum[0], abs(Fraction(h, 2**30)+Fraction(l, 2**46)-target))
        maximum[1] = max(maximum[1], abs(Fraction(s, 2**30)+Fraction(l, 2**46)-target-Fraction(row["skip_target"][f])))
    return [words(v) for v in values], aliases, [float(value) for value in maximum]


def profile_report(raw, public, seen):
    profile = raw["profile"]
    n, b, fields = (profile[k] for k in ("n", "panel", "fields"))
    field_runs = [(f, start) for start in range(0, 32, b) for f in fields]
    require(RING_T.keys() >= set(fields) and [d["index"] for d in raw["draws"]] == [0, 1], "frozen field and draw geometry")
    expected = {(f, start): expectations(public["rows"][start:start+b], f) for f, start in field_runs}
    replies, aliases, error = ref_values(public, profile)
    ledger = None
    peaks = Counter()
    phase_pairs = quotient = ambient = skip_phases = 0
    for draw in raw["draws"]:
        key = draw["realized_shared_relin_key"]
        wire(key, "relinearization", 32*n+96, seen)
        require(draw["secret_positive_count"] >= 0 and draw["secret_negative_count"] >= 0
                and draw["secret_positive_count"] + draw["secret_negative_count"] == 32, "signed native secret")
        require([(r["field"], r["panel_start"]) for r in draw["field_runs"]] == field_runs
                and draw["weighted_crt_features"] == 2048 and draw["exact_residual_crt_features"] == 2048-len(aliases)
                and draw["signed_crt_query_major_sha256"] == replies and draw["residual_centered_crt_aliases"] == aliases,
                "missing expected native fields or incorrect signed CRT features")
        for k, want in zip(("max_absolute_projection_error", "max_absolute_residual_error"), error, strict=True):
            require(math.isfinite(draw[k]) and abs(draw[k]-want) <= 2e-15, "binary64 reporting differs from exact target")
        charged = Counter()
        for r in draw["field_runs"]:
            f, start = r["field"], r["panel_start"]
            roots, expected_digests = expected[f, start]
            require(r["relin_sha256"] == key["sha256"] and r["plaintext_ring_degree"] == RING_T[f]
                    and r["roots"] == roots and [c["channel"] for c in r["fragments"]] == ["high", "fine"], "material sharing/key geometry")
            for attr, name in (("same_realized_value_both_channels", "value_qp"), ("high_mean", "mean_qp")):
                charged["prepared_qp_request"] += wire(r[attr], name, 32*n+334, seen)
            charged["encrypted_skip_request"] += wire(r["encrypted_skip_input"], "skip_q", 16*n+318, seen)
            for attr in ("value_native_error_peak", "mean_native_error_peak", "skip_native_error_peak"):
                require(type(r[attr]) is int and 0 <= r[attr] <= 19, f"native phase input error {attr}")
                peaks[attr] = max(peaks[attr], r[attr])
            for i, fragment in enumerate(r["fragments"]):
                charged["prepared_qp_request"] += wire(fragment["gain"], "gain_qp", 32*n+334, seen)
                wire(fragment["degree_two_tensor"], "qp_tensor", 48*n+358, seen)
                wire(fragment["degree_two_lowered"], "q_lowered", 24*n+334, seen)
                charged["factored_reply"] += wire(fragment["degree_one_result"], "q_result", 16*n+318, seen)
                require(fragment["exact_quotient_coordinates"] == 3*n
                        and fragment["pre_and_post_mod_down_phase_pairs"] == b*64
                        and fragment["skip_phase_coordinates"] == (0 if i else b*64), "missing exact sampled checkpoints")
                phase_pairs += fragment["pre_and_post_mod_down_phase_pairs"]
                quotient += fragment["exact_quotient_coordinates"]
                skip_phases += fragment["skip_phase_coordinates"]
                for attr in ("gain_native_error_peak", "post_product_local_error_peak", "relin_error_peak"):
                    require(type(fragment[attr]) is int and fragment[attr] >= 0, "invalid phase error receipt")
                    peaks[attr] = max(peaks[attr], fragment[attr])
                require(fragment["gain_native_error_peak"] <= 19, "unexpected prepared gain sampler residual")
                readout(fragment["before_relin"], expected_digests[i], f, n, b, peaks)
                readout(fragment["after_relin"], expected_digests[i], f, n, b, peaks)
                ambient += 2*n
                if i == 0:
                    wire(fragment["successor_result"], "q_skip_added", 16*n+318, seen)
                    readout(fragment["after_skip"], expected_digests[2], f, n, b, peaks)
                    ambient += n
                else:
                    require("after_skip" not in fragment and fragment["successor_result"]["bytes"] == 0, "fine branch mutated by skip")
        require(ledger is None or ledger == charged, "draw geometry changed")
        ledger = charged
    fragments = 2 * len(field_runs)
    return {"fresh_draws": 2, "selected_field_residues_per_draw_before_and_after_relin_each": fragments*b*64,
            "projection_crt_features_per_draw": 2048, "capacity_rejected_residual_features_per_draw": len(aliases),
            "first_capacity_alias": aliases[0] if aliases else None, "max_exact_model_projection_error": error[0],
            "max_exact_model_residual_error": error[1], "native_unsigned_ambient_checks": ambient,
            "native_centered_component_quotients": quotient, "native_selected_pre_and_post_phase_pairs": phase_pairs,
            "native_selected_successor_phase_checks": skip_phases, "observed_phase_and_decoder_peaks": dict(peaks),
            "per_draw_actual_wire_bytes": dict(ledger) | {"serialized_relinearization_key": 32*n+96},
            "modeled_per_draw_operations": {"high_qp_tensors": fragments, "encrypted_high_mean_additions": len(field_runs),
                 "separate_component_mod_downs_before_relin": 3*fragments, "stock_relinearizations": fragments,
                 "encrypted_skip_additions": len(field_runs), "q_or_p_limb_transforms": (6+7)*fragments,
                 "tensor_coefficient_positions_per_limb": n*fragments,
                 "explicit_ciphertext_object_capacity_per_serial_field_high_branch_bytes": 27*n*8,
                 "basis_extender_borrowed_scratch_bytes_per_active_component": 2*n*8}}


def replay(raw):
    material = fixture_bytes()
    public = strict_json(material)
    require(raw["schema"] == "mollu/batch-219/native-small-field-receiver/v1"
            and raw["status"] == "receivers_pass_four_successor_only" and raw["fixture_sha256"] == sha256(material).hexdigest()
            and all(raw[k] == v for k, v in MODULI.items()) and raw["signed_secret_weight"] == 32
            and raw["gaussian_sigma"] == 3.2 and raw["gaussian_bound"] == 19.2 and raw["lattigo"] == "v6.2.0"
            and is_digest(raw["source_revision"], 40) and is_digest(raw["binary_sha256"])
            and [p["profile"] for p in raw["profiles"]] == list(PROFILES), "native receipt, workload or profile binding")
    require(DRIVERS <= raw["source_sha256"].keys(), "missing native source")
    for name, digest in raw["source_sha256"].items():
        require(Path(name).name == name and file_sha256(ROOT / "experiments/quantized" / name) == digest, f"changed native source {name}")
    require(LOG.read_text().endswith("\nPASS\n"), "missing native Go completion")
    seen = set()
    return {"decision": raw["status"], "public_fixture_sha256": raw["fixture_sha256"],
            "profiles": {p["profile"]["name"]: profile_report(p, public, seen) for p in raw["profiles"]}}


if __name__ == "__main__":
    print(json.dumps(replay(strict_json(RAW.read_bytes())), indent=2, sort_keys=True, allow_nan=False))
