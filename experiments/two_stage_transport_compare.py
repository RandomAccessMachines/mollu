"""Replay and validate the frozen Batch 049 compact-transport campaign."""

import argparse
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import median

from experiments.centered_digits import ROOT
from experiments.two_stage_column_compare import (
    ERRORS, HALF_ARMS, PROFILE_FIELDS, TIMES, arm_sample, digest, pair_contrast, validate,
)

SOURCE = ROOT / "benchmarks/batch-049-column-transport-m1max.json"
NATIVE = ROOT / "benchmarks/batch-048-half-ring-comparison-m1max.json"
PROFILES = HALF_ARMS[:3]
ORDER = (0, 1, 5, 2, 4, 3)
NATIVE_MATCH = (*PROFILE_FIELDS, "degree", "queries", "slots", "input_ciphertexts", "output_ciphertexts")
WIRE_TIMES = ("request_pack_ns", "request_unpack_ns", "response_pack_ns", "response_unpack_ns")


def wire_bits(moduli, layout):
    widths = [(q - 1).bit_length() for q in moduli]
    if layout == "tight":
        return sum(widths)
    groups = 0
    k = 0
    while k < len(widths):
        take = 2 if k + 1 < len(widths) and widths[k] + widths[k + 1] <= 64 else 1
        k += take
        groups += 1
    return 64 * groups


def frame_bytes(moduli, layout, n, components, count):
    return 32 + n * components * count * wire_bits(moduli, layout) // 8


def analysis(raw, native):
    data = json.loads(raw)
    if (data["schema"], data["fixture_sha256"], data["model_sha256"], data["gomaxprocs"],
            data["gogc_environment"], data["timing_eligibility"]) != (
        "mollu/batch-049/column-transport/v1", digest(ROOT / "benchmarks/batch-047-columns-fixture.json"),
        digest(ROOT / "benchmarks/batch-046-learned-two-stage-model.json"), 1, "100", "diagnostic"
    ):
        raise ValueError("unexpected comparison identity")
    base = validate(json.loads(native))
    arms = [(layout, profile) for layout in ("words", "tight") for profile in PROFILES]
    blocks = {arm: [] for arm in arms}
    words = [(key, pos, arms[(offset + key) % len(arms)]) for key in range(len(arms))
             for pos, offset in enumerate(ORDER)]
    ids = {}
    for row, (key, pos, arm) in zip(data["observations"], words, strict=True):
        layout, profile = arm
        if (row["key_block"], row["order_position"], row["wire_format"], row["profile"]) != (key, pos, layout, profile):
            raise ValueError("observed encoding or order differs from the frozen plan")
        control = base[profile][0]
        if any(row[k] != control[k] for k in NATIVE_MATCH):
            raise ValueError("physical geometry, sampler, or level differs from Batch 048")
        binding = (row["request_frame_id"], row["response_frame_id"])
        if any(len(h) != 64 or bytes.fromhex(h).hex() != h for h in binding) or binding[0] == binding[1]:
            raise ValueError("invalid public frame identifiers")
        if ids.setdefault(arm, binding) != binding:
            raise ValueError("format identity changed between key blocks")
        if len(row["observations"]) != 2:
            raise ValueError("missing validation group")
        outcomes = []
        for s in (row["warmup"], *row["observations"]):
            want_request = frame_bytes(row["q"], layout, row["degree"], 2, 64)
            want_reply = frame_bytes(row["q"][:row["output_level"] + 1], layout, row["degree"], 5, 10)
            if (s["request_serialized_bytes"], s["response_serialized_bytes"]) != (want_request, want_reply):
                raise ValueError("emitted bytes differ from the frame width")
            stages = TIMES + WIRE_TIMES
            if any(type(s[k]) is not int or s[k] <= 0 for k in stages) or sum(s[k] for k in stages) != s["complete_ns"]:
                raise ValueError("missing transport time or inconsistent timed boundary")
            limit = 0 if row["t"] is not None else 0.25
            if any(not isfinite(s[e]) or s[e] < 0 for e in ERRORS):
                raise ValueError("invalid numerical observation")
            passed = not s.get("failure") and all(s[e] <= limit for e in ERRORS)
            if s["passed"] is not passed:
                raise ValueError("invalid score gate")
            outcomes.append(passed)
        if row["accuracy_gate"] is not all(outcomes):
            raise ValueError("invalid block gate")
        blocks[arm].append(row)
    if len(set(x for pair in ids.values() for x in pair)) != 2 * len(arms):
        raise ValueError("frame identities are not distinct between roles and arms")
    summaries = {}
    for (layout, profile), series in blocks.items():
        profile_report = arm_sample(series)
        samples = [s for row in series for s in row["observations"]]
        profile_report["median_wire_ns"] = median(sum(s[k] for k in WIRE_TIMES) for s in samples)
        profile_report["median_wire_stages_ns"] = {k: median(s[k] for s in samples) for k in WIRE_TIMES}
        summaries[layout + "/" + profile] = profile_report
    pairs = []
    for left, right in (("words", "words"), ("tight", "tight"), ("tight", "words")):
        for opponent in PROFILES[1:]:
            left_blocks, right_blocks = blocks[left, PROFILES[0]], blocks[right, opponent]
            pair = pair_contrast(left_blocks, right_blocks)
            pair.update({"left_format": left, "right_format": right})
            if pair["passes_both_accuracy"]:
                def total(block):
                    return block["setup_ns"] + sum(s["complete_ns"] for s in block["observations"])
                pair["setup_plus_two_observations_paired_ratio"] = median(
                    total(a) / total(b) for a, b in zip(left_blocks, right_blocks, strict=True))
            pairs.append(pair)
    return {"input_sha256": sha256(raw).hexdigest(), "native_geometry_sha256": sha256(native).hexdigest(),
            "timing_eligibility": data["timing_eligibility"], "arms": summaries, "paired": pairs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", nargs="?", type=Path, default=SOURCE)
    args = parser.parse_args()
    print(json.dumps(analysis(args.receipt.read_bytes(), NATIVE.read_bytes()), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
