"""Verify the raised cubic lookup at the screened source and ring settings."""

import argparse
import json
from pathlib import Path

from experiments.stories_categorical_cubic import (
    B099, B102, ROOT, SOURCES, archived, check_draw, confirm_fixture, digest, emit, folded_words,
)


B106 = B102.parent / "batch-106-raised-cubic"


def replay(raw_path, binary=None):
    fixture_path = archived(B102)
    fixture, raw = (json.loads(p.read_bytes()) for p in (fixture_path, raw_path))
    confirm_fixture(fixture)
    expected = {
        "schema": "mollu/batch-106/raised-cubic/v1", "fixture_sha256": digest(fixture_path),
        "gomemlimit": "2000MiB", "gogc": "100", "gomaxprocs": 2, "degree": 2048, "rank": 1,
        "short_dim": 630, "block_size": 2, "log2_lwe_sigma": -15, "log2_glwe_sigma": -50,
        "gadget_base_bits": [15, 11], "gadget_digits": [2, 3], "rotations_per_head": 2, "modes": ["d2", "d3"],
        "sources_sha256": {s: digest(ROOT/"experiments/quantized"/s) for s in ("stories_raised_cubic_test.go", *SOURCES)},
    }
    if any(raw[k] != v for k, v in expected.items()) or (binary and raw["binary_sha256"] != digest(binary)):
        raise ValueError("detached executable or changed profile")
    previous = json.loads(Path(str(B102)+"-raw.json").read_bytes())
    keys = {d["key_sha256"] for d in previous["draws"]}
    seen = {p["input_sha256"] for d in previous["draws"] for p in d["probes"]}
    if [d["draw"] for d in raw["draws"]] != [0, 1]:
        raise ValueError("missing fresh cohort")
    caps = json.loads(B099.read_bytes())["lane_caps_torus_words"]["future_1024-2"]
    fold = folded_words(fixture)
    modes = {mode: [] for mode in raw["modes"]}
    for d in raw["draws"]:
        packets = {p["input_sha256"] for p in d["probes"]}
        new_keys = set(d["key_sha256"])
        if (len(packets) != 94 or len(d["probes"]) != 94 or packets & seen
                or len(new_keys) != 2 or new_keys & keys
                or d["serialized_key_bytes"] != [4*630*2048*digits*8+40 for digits in (2, 3)]
                or not 0 <= d["source_key_weight"] <= 315+1418):
            raise ValueError("wrong or reused public hashes or bank geometry")
        if any(p["modes"][0]["coarse_address"] != p["modes"][1]["coarse_address"] for p in d["probes"]):
            raise ValueError("addresses differ between paired bank arms")
        seen.update(packets)
        keys.update(new_keys)
        for i, mode in enumerate(raw["modes"]):
            modes[mode].append(check_draw(d, fixture, caps, i, fold, mode_count=2))
    return {
        "schema": "mollu/batch-106/paired-replay/v1", "raw_sha256": digest(raw_path),
        "fixture_sha256": digest(fixture_path), "draws_by_mode": modes,
        "mode_gates": {mode: all(d["gate_passes"] for d in ds) for mode, ds in modes.items()},
        "source_key_weights": [d["source_key_weight"] for d in raw["draws"]], "frozen_lane_caps": caps,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path(str(B106)+"-raw.json"))
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    emit(replay(args.raw, args.binary))


if __name__ == "__main__":
    main()
