"""Replay the native Stories parity reply against the exact B245 oracle."""

import argparse
from fractions import Fraction
import json
from pathlib import Path

from experiments.b246_reply_overlay import payload
from experiments.execution_provenance import file_sha256, is_digest, require, sha256, strict_json


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
SOURCE = ROOT / "experiments/quantized"
STEM = "batch-246-stories-parity-reply"
DRIVER = "stories_b246_parity_reply_test.go"
DEGREE = 8192


def replay(path, log, binary=None):
    raw = strict_json(path.read_bytes())
    exact = strict_json((BENCH / "batch-245-stories-parity-reply.json").read_bytes())
    require(raw["schema"] == "mollu/batch-246/stories-parity-reply/v1" and raw["passed"] is True
            and raw["profile"] == {"name": "three_relaxed", "n": DEGREE, "panel": 16, "fields": exact["fields"]}
            and raw["q"] == exact["q"] and raw["p"] == exact["p"]
            and raw["galois_element"] == DEGREE + 1 and raw["secret_weight"] == 32 and raw["go_max_procs"] == 2
            and raw["gaussian_sigma"] == 3.2 and raw["gaussian_bound"] == 19.2,
            "changed B246 native receiver policy or failed sample")
    require(raw["fixture_sha256"] == exact["input_sha256"] and raw["overlay_source_sha256"] == sha256(payload())
            and is_digest(raw["source_revision"], 40) and is_digest(raw["binary_sha256"])
            and log.read_text().endswith("\nPASS\n"), "native B246 executable, overlay or fixture mismatch")
    if binary is not None:
        require(file_sha256(binary) == raw["binary_sha256"], "wrong B246 compiled executable")
    sources = raw["source_sha256"]
    require(DRIVER in sources and "stories_b219_small_field_receiver_test.go" in sources, "missing receiver sources")
    for name, digest in sources.items():
        require(Path(name).name == name and file_sha256(SOURCE / name) == digest, "native B246 source hash changed")

    exact_panels = exact["panel_field_checks"]
    seen = set()

    def wire(obj, name, size):
        stamp = obj["sha256"]
        require(obj["name"] == name and obj["bytes"] == size and is_digest(stamp) and stamp not in seen,
                "bad or reused B246 native wire material")
        seen.add(stamp)
        return size

    draws = raw["draws"]
    require(len(draws) == 2 and len(exact_panels) == 6, "incomplete B246 draw or field count")
    results = []
    for draw in draws:
        model_error = draw["maximum_model_residual_error"]
        require(draw["signed_crt_residual_features"] == exact["each_signed_crt_feature_count"] == 2048
                and draw["signed_crt_sha256"] == exact["signed_crt_high_fine_sha256"]
                and type(model_error) is float and 0 <= model_error <= 5e-4
                and abs(model_error - float(Fraction(exact["ideal_max_absolute_model_error"]))) <= 2e-15,
                "B246 exact CRT numerators or model fidelity changed")
        relin = wire(draw["shared_relinearization"], "relinearization", 32 * DEGREE + 96)
        added = wire(draw["shared_galois"], "parity_galois", 32 * DEGREE + 112)
        incoming = baseline = packed = ambient = selected = arg = error = 0
        for panel, clean in zip(draw["field_panels"], exact_panels, strict=True):
            require(panel["field"] == clean["field"] and panel["panel_start"] == clean["panel_start"]
                    and panel["galois_sha256"] == draw["shared_galois"]["sha256"]
                    and panel["field_scale"] == exact["residue_scale"] == 2
                    and panel["selected_coefficient_sha256"] == clean["selected_high_fine_sha256"]
                    and panel["ordered_query_sha256"] == clean["query_high_fine_sha256"],
                    "B246 common key, field order or exact release fingerprint differs")
            require(panel["prepared_inputs_and_skip_bytes"] == 4 * (32 * DEGREE + 334) + (16 * DEGREE + 318)
                    and panel["whole_ring_coefficients"] == DEGREE and panel["selected_coefficients_per_channel"] == 1024
                    and 0 <= panel["max_abs_switch_error"] <= 18
                    and 0 <= panel["max_abs_centered_argument"] <= 6395492348 < raw["q"] // 2,
                    "changed B246 prepared wire, missing coefficient checks or failed centered phase guard")
            frame = 16 * DEGREE + 318
            baseline += wire(panel["high_after_skip"], "q_skip_added", frame) + wire(panel["fine"], "q_result", frame)
            packed += wire(panel["parity_reply"], "parity_reply", frame)
            incoming += panel["prepared_inputs_and_skip_bytes"]
            ambient += panel["whole_ring_coefficients"]
            selected += 2 * panel["selected_coefficients_per_channel"]
            arg = max(arg, panel["max_abs_centered_argument"])
            error = max(error, panel["max_abs_switch_error"])
        results.append({"prepared_inputs_and_skip_bytes": incoming, "ordinary_reply_bytes": baseline, "packed_reply_bytes": packed,
                        "common_relin_bytes": relin, "added_parity_key_bytes": added,
                        "baseline_first_request_and_keys_bytes": incoming + baseline + relin,
                        "packed_first_request_and_keys_bytes": incoming + packed + relin + added,
                        "first_request_and_keys_saving_bytes": baseline - packed - added,
                        "max_abs_centered_argument": arg, "max_abs_switch_error": error, "model_residual_error": model_error,
                        "whole_ring_coefficients": ambient, "selected_coefficients": selected,
                        "signed_crt_residual_features": draw["signed_crt_residual_features"]})
    return {"schema": "mollu/batch-246/stories-parity-reply-replay/v1", "raw_sha256": file_sha256(path),
            "exact_B245_sha256": file_sha256(BENCH / "batch-245-stories-parity-reply.json"),
            "draws": results, "galois_calls_per_draw": 6, "maximum_ordinary_frame_objects": 12, "packed_frame_objects": 6}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=BENCH / (STEM + "-raw.json"))
    parser.add_argument("--log", type=Path, default=BENCH / (STEM + ".log"))
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(args.raw, args.log, args.binary), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require((BENCH / (STEM + "-replay.json")).read_text() == result, "B246 archive summary changed")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
