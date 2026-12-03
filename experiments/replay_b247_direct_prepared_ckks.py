"""Reconstruct the exact B247 prepared residual and validate native release evidence."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from experiments.stories_b219_small_field_receiver import fixture_bytes


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
STEM = "batch-247-direct-prepared-ckks"
Q = 36028797017456641
N = 16384
GATE = Fraction(1, 2000)
FIXTURE_SHA256 = "17729e06b0fc164037f0d033f07269fa5da5287dc998b679e1f3f917b68b8dc0"
NATIVE_SOURCE_SHA256 = "bbdab997b973d3d581d9ebe27948016d6f82da2064327e491d9b522b8ba0150b"
B246_INPUT, B246_REPLY, B246_KEYS = 7087812, 788340, 524496


def check(ok, message):
    if not ok:
        raise ValueError(message)


def valid_hash(value, length=64):
    return isinstance(value, str) and len(value) == length and all(c in "0123456789abcdef" for c in value)


def load(raw):
    def reject(token):
        raise ValueError(f"nonfinite JSON token {token}")
    return json.loads(raw, parse_constant=reject)


def prepared_references(data):
    """Derive independent pair identities, full dot words, and clear encoder headroom."""
    digest = sha256()
    points = []
    peaks = [Fraction(0)] * 4
    for row in data["rows"]:
        gains = [Fraction(a, 2**17) + Fraction(b, 2**33) for a, b in zip(*row["gain"], strict=True)]
        for feature, differences in enumerate(row["differences"]):
            values = [Fraction(d, 2**13) for d in differences]
            offset = Fraction(row["mean"][feature], 2**30) + Fraction(row["skip_f13"][feature], 2**13)
            unpaired = sum(g * d for g, d in zip(gains, values, strict=True)) + offset
            pair_total = Fraction(0)
            for i, j in ((0, 4), (1, 5), (2, 6), (3, 7)):
                product_real = gains[i]*values[i] + gains[j]*values[j]
                if i == 0:
                    product_real += offset
                product_imag = gains[j]*values[i] - gains[i]*values[j]
                pair_total += product_real
                sums = (abs(gains[i])+abs(gains[j]), abs(values[i])+abs(values[j]), abs(offset),
                        abs(product_real)+abs(product_imag))
                peaks = list(map(max, peaks, sums))
            word = unpaired * 2**46
            check(unpaired == pair_total and word.denominator == 1, "paired clear arithmetic disagreement")
            digest.update(struct.pack("<q", word.numerator))
            points.append((unpaired, row["projection_target"][feature], row["skip_target"][feature], row["tokens"], feature))
    radii = [Fraction(Q//2, 2**s) for s in (25, 25, 50, 50)]
    check(all(peak < radius for peak, radius in zip(peaks, radii, strict=True)), "clear canonical headroom failed")
    return points, digest.hexdigest(), peaks, radii


def audit(source, binary=None, fixture=None):
    encoded = fixture_bytes() if fixture is None else fixture.read_bytes()
    check(sha256(encoded).hexdigest() == FIXTURE_SHA256, "fixture bytes changed")
    got = source.read_bytes()
    raw = load(got)
    check((raw["schema"],raw["status"],raw["timing_class"],raw["fixture_sha256"]) ==
          ("mollu/batch-247/direct-prepared-ckks/v1", "complete", "accuracy_only", FIXTURE_SHA256), "wrong evidence scope")
    native = ROOT / "experiments/quantized/stories_b247_direct_prepared_ckks_test.go"
    check(sha256(native.read_bytes()).hexdigest() == NATIVE_SOURCE_SHA256 and valid_hash(raw["source_revision"],40)
          and valid_hash(raw["binary_sha256"]) and raw["go_version"].startswith("go1."), "missing source or executable binding")
    if binary is not None:
        check(sha256(binary.read_bytes()).hexdigest() == raw["binary_sha256"], "wrong native executable")
    check((raw["ring_degree"], raw["slots"], raw["q"], raw["p"], raw["input_log2_scales"], raw["public_key_bytes"],
          raw["evaluation_key_bytes"]) == (N, N//2, [Q], [], [25, 25, 50], 0, 0), "wrong native deployment profile")
    points, numerator_sha, peaks, radii = prepared_references(load(encoded))
    check(len(points) == 2048 and raw["clear_f46_sha256"] == numerator_sha, "exact cases or clear numerator digest changed")
    check(raw["maximum_clear_model_error"] == max(abs(float(r)-p-s) for r,p,s,_,_ in points), "clear error receipt changed")
    clear = max(abs(r-Fraction(p)-Fraction(s)) for r,p,s,_,_ in points)
    check(clear <= GATE, "clear fixture fails prerequisite")

    comparator_path = BENCH / "batch-246-stories-parity-reply-replay.json"
    if comparator_path.is_file():
        comparator = load(comparator_path.read_bytes())
        check(len(comparator["draws"]) == 2 and all(
            d["prepared_inputs_and_skip_bytes"] == B246_INPUT and d["packed_reply_bytes"] == B246_REPLY and
            d["packed_first_request_and_keys_bytes"] == B246_INPUT+B246_REPLY+B246_KEYS for d in comparator["draws"]),
            "native B246 comparator differs from the frozen totals")
    check([d["draw"] for d in raw["draws"]] == [0,1], "wrong number or order of cryptographic draws")
    wires = set()
    draws = []
    for d in raw["draws"]:
        check((d["reply_degree"],d["reply_level"],d["reply_slots"],d["reply_log2_scale"]) == (2,0,N//2,50), "wrong reply metadata")
        frames = d["inputs"] + [d["reply"]]
        check([(w["name"],w["bytes"]) for w in frames] == [("gain",262462), ("difference",262462),
            ("merged_mean_skip",262462), ("paired_degree_two_residual",393550)], "incomplete or invalid charged frames")
        for w in frames:
            check(valid_hash(w["sha256"]) and w["sha256"] not in wires, "missing or reused frame identity")
            wires.add(w["sha256"])
        first, repeat = B246_INPUT+B246_REPLY+B246_KEYS, B246_INPUT+B246_REPLY
        total = sum(w["bytes"] for w in frames)
        check(d["total_bytes"] == total and d["input_bytes"] == total-d["reply"]["bytes"], "incorrect prepared packet sum")
        y = d["decoded_real_residual"] or []
        check(len(y) == len(points) or (not d["passed"] and d.get("failure", "").startswith("nonfinite")),
              "missing decrypted final coordinates")
        required = all(math.isfinite(x) for x in y)
        check(required and math.isfinite(d["maximum_packed_complex_error"]) and
              d["maximum_packed_complex_error"] >= 0 and 0 <= d["packed_worst_slot"] < N//2, "invalid packed or final error")
        if len(y) == len(points):
            native = max(abs(x-float(r)) for x,(r,_,_,_,_) in zip(y,points,strict=True))
            model = max(abs(x-p-s) for x,(_,p,s,_,_) in zip(y,points,strict=True))
            exact_errors = [abs(Fraction(x)-Fraction(p)-Fraction(s)) for x,(_,p,s,_,_) in zip(y,points,strict=True)]
            worst = exact_errors.index(max(exact_errors))
            check(d["maximum_residual_ckks_error"] == native and d["maximum_residual_model_error"] == model,
                  "native error summary does not match decoded release")
            admitted = max(exact_errors) <= GATE and total < first
            check(d["passed"] is admitted and admitted != bool(d.get("failure")), "native admission differs from recomputed evidence")
            draws.append({"draw": d["draw"], "passed": admitted, "dimensions": len(y), "model_error_exact": str(max(exact_errors)),
                          "ckks_error": native, "packed_complex_diagnostic": d["maximum_packed_complex_error"],
                          "worst_token_pair": points[worst][3], "worst_feature": points[worst][4], "total_bytes": total})
        else:
            draws.append({"draw": d["draw"], "passed": False, "failure": d["failure"], "total_bytes": total})
    admitted = all(d["passed"] for d in draws)
    check(raw["passed"] is admitted, "archived batch decision differs from draw gates")
    return {"schema": "mollu/batch-247/direct-prepared-ckks-replay/v1", "raw_sha256": sha256(got).hexdigest(),
            "clear_f46_sha256": numerator_sha, "maximum_clear_model_error_exact": str(clear),
            "coefficient_headroom": {"max_slot_l1": list(map(str,peaks)), "centered_radius": list(map(str,radii))},
            "compared_native_frames": {"B246_first_bytes": first, "B246_recurrent_bytes": repeat,
                "B247_first_and_recurrent_bytes": total, "CKKS_first_bytes_saved": first-total, "CKKS_recurrent_bytes_saved": repeat-total},
            "draws": draws, "passed": admitted}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=BENCH/(STEM+"-raw.json"))
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--require-admission", action="store_true")
    args = parser.parse_args()
    result = audit(args.raw,args.binary,args.fixture)
    output = json.dumps(result,sort_keys=True,indent=2)+"\n"
    if args.verify:
        check(output == (BENCH/(STEM+"-replay.json")).read_text(), "deterministic B247 archive replay differs")
        print("B247 native residual and wire evidence matches")
    else:
        print(output,end="")
    if args.require_admission and not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
