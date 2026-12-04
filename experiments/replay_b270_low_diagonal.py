"""Replay the frozen B270 first-gate rejection from native binary64 outputs."""

import argparse
import base64
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from experiments.execution_provenance import is_digest, strict_json
from experiments.replay_b263_paired_head import exact_fixture
from experiments.replay_b264_paired_chunk import Q, P, SLOTS, wire
from experiments.replay_b265_paired_transport import bank_bytes
from experiments.stories_b219_small_field_receiver import fixture_bytes


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "benchmarks/batch-270-low-diagonal-rms-raw.json"
SOURCE = "5d684ca6c8a904c40d70240b9c050fd3397e9f5c"


def replay(path):
    raw = path.read_bytes()
    observed = strict_json(raw)
    prepared = fixture_bytes()
    model = (ROOT / "benchmarks/batch-170-residual-rms-fixture.json").read_bytes()
    frozen = (ROOT / "research/batches/270-low-diagonal-rms-spec.md").read_bytes()
    hashes = {"fixture_sha256": sha256(prepared).hexdigest(), "b170_sha256": sha256(model).hexdigest(),
              "spec_sha256": sha256(frozen).hexdigest()}
    assert all(observed[k] == v for k, v in hashes.items())
    words, refs, _ = exact_fixture(strict_json(prepared), strict_json(model))
    assert observed["clear_f46_sha256"] == words
    assert observed["source_revision"] == SOURCE and is_digest(observed["binary_sha256"])
    assert observed["schema"] == "mollu/b270/native-low-diagonal-rms/v1"
    assert observed["q"] == list(Q) and observed["p"] == [P]
    assert observed["status"] == "complete" and observed["accepted"] is False
    assert len(observed["blocks"]) == 1 and observed["blocks"][0]["draw"] == 0
    block = observed["blocks"][0]
    seen = set()
    bank = block["producer_seeded_keys"]
    seeded, expanded = bank_bytes({"union_keys": bank, "key_sha256": bank[0]["seeded_wire"]["sha256"]}, seen)
    assert (seeded, expanded) == (2360656, 4718592)
    result = {}
    for name, arm in zip("BC", block["arms"], strict=True):
        assert arm["arm"] == name and arm["qualified"] is False and arm["first_failure"] == "residual"
        assert not arm["new_keys"] and not arm["new_required_galois_elements"] and arm["matrix_coefficient_bytes"] == 0
        assert "chart" not in arm
        scales = [20] * 4 + [40] if name == "B" else [19, 20, 19, 20, 39]
        assert arm["input_scale_hex"] == [f"0x1p+{s}" for s in scales]
        request = [wire(frame, f"request_{j}", Q, 2, 334, seen) for j, frame in enumerate(arm["request"])]
        assert request == [262478] * 5
        state = arm["residual"]
        meta = state["metadata"]
        assert (meta["n"], meta["slots"], meta["level"], meta["degree"], meta["log_rows"], meta["log_cols"],
                meta["is_batched"], meta["is_ntt"], meta["is_montgomery"], meta["scale_hex"]) == (
            8192, SLOTS, 1, 1, 0, 12, True, True, False, "0x1p+51")
        residual_bytes = wire(state["frame"], "restored_residual", Q, 2, 334, seen)
        values = base64.b64decode(state["decoded"]["slot_components_le"], validate=True)
        assert len(values) == 16 * SLOTS
        maxima = [F(0), F(0)]
        rejected = [0, 0]
        first_failure = None
        for slot, (x, y) in enumerate(struct.iter_unpack("<dd", values)):
            assert math.isfinite(x) and math.isfinite(y)
            stride = 32 if name == "B" else 16
            query, feature = slot % stride, slot // stride % 64
            j = 64 * query + feature
            for which, target in enumerate(refs):
                imag = target[j + 1024] if name == "C" else 0
                sq = (F(x) - target[j])**2 + (F(y) - imag)**2
                maxima[which] = max(maxima[which], sq)
                if sq > F(1, 2000)**2:
                    rejected[which] += 1
                    if first_failure is None:
                        first_failure = slot
        assert all(e > F(1, 2000)**2 for e in maxima)
        errors = list(map(math.sqrt, maxima))
        for a, field in zip(errors, ("max_complex_exact_prepared_error", "max_complex_model_error"), strict=True):
            assert abs(a - state["decoded"][field]) < 2e-14
        assert state["decoded"]["failure"] == f"complex accuracy or energy channel at slot {first_failure}"
        result[name] = {"max_complex_prepared_model": errors, "slots_failed_prepared_model": rejected,
                        "first_failing_slot": first_failure, "request_and_failed_residual_bytes": sum(request) + residual_bytes}
    return {"source_revision": SOURCE, "raw_sha256": sha256(raw).hexdigest(), "arms": result,
            "producer_seeded_bytes": seeded, "producer_expanded_coefficient_bytes": expanded,
            "additional_diagonal_keys_generated": 0, "decision": "reject_both_retuned_producers_at_original_residual_gate"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, default=RAW, nargs="?")
    args = parser.parse_args()
    print(json.dumps(replay(args.raw), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
