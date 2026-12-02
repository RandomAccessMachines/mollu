"""Lock the degree-eight interpolant and check it on a new Stories260K capture."""

import argparse
import json
from pathlib import Path

import numpy as np

from experiments import capture_stories_ffn as capture
from experiments import stories_ffn_integrated as integrated
from experiments import stories_ffn_interval as interval
from experiments import stories_ffn_screen as screen


PROMPTS = capture.ROOT / "research/fixtures/stories260k-ffn-054-prompts.json"
PROMPTS_HASH = "b4af584d9f020851b4a03ae0e0ac5b89d3a8727d732f4066ed439cb86f388d00"
SOURCE = capture.ROOT / "benchmarks/batch-052-stories-ffn-transfer.json"
SOURCE_HASH = "8178b60a216a7b2f0a71b369171bcceb6796fd589bf886029c6318f39ce53825"
STEP = 1 / 64


def lock(previous, earlier, transfer):
    source = json.loads(capture.pinned(SOURCE.read_bytes(), SOURCE_HASH, "degree-eight source receipt"))
    old, old_hash, tensors, weights = screen.read_capture(previous)
    extra, extra_hash, earlier_values, _ = screen.read_capture(
        earlier, integrated.PROMPTS, integrated.PROMPTS_HASH)
    old_transfer, transfer_hash, transfer_values, _ = screen.read_capture(
        transfer, interval.PROMPTS, interval.PROMPTS_HASH)
    weights_hash = old["weights"]["sha256"]
    if (extra["weights"]["sha256"] != weights_hash or old_transfer["weights"]["sha256"] != weights_hash
            or source["profile"]["weights_sha256"] != weights_hash
            or old_transfer["trace"]["sha256"] != source["new_capture"]["trace"]["sha256"]):
        raise ValueError("previous degree-eight observations differ from the archived model")
    count = integrated.NCAL
    if not all(np.array_equal(tensors[key][:count], prior[key][:count])
               for key in tensors for prior in (earlier_values, transfer_values)):
        raise ValueError("original calibration contexts changed")
    fit, = [item for item in source["profile"]["fits"] if item["degree"] == 8]
    coefficients = fit["chebyshev"]
    antiderivative = integrated.export_integral(coefficients)
    leading, factors, factor_error = interval.balanced_factors(coefficients)
    profile = {
        "schema": "mollu/batch-054/stories260k-degree-eight-profile/v1",
        "source_transfer_sha256": SOURCE_HASH, "source_fit_profile_sha256": source["profile"]["profile_sha256"],
        "calibration_manifest_sha256": old_hash, "additional_manifest_sha256": extra_hash,
        "earlier_transfer_manifest_sha256": transfer_hash, "weights_sha256": weights_hash,
        "gate_scale": integrated.GATE_SCALE, "chosen": fit, "antiderivative": antiderivative,
        "complex_step": STEP, "real_factors": factors, "real_leading": leading,
        "real_factor_rational_error_bound_on_unit_interval": factor_error,
        "exact_box_bound": integrated.box_bound(coefficients, antiderivative, STEP, weights["w2"]),
    }
    return {**profile, "profile_sha256": integrated.profile_digest(profile)}


def replay(previous, earlier, transfer, fresh, profile_path, go_fixture):
    profile = json.loads(profile_path.read_text())
    if profile["profile_sha256"] != lock(previous, earlier, transfer)["profile_sha256"]:
        raise ValueError("degree-eight execution profile differs from the locked upstream fit")
    return integrated.evaluate(
        previous, fresh, profile_path, go_fixture, prompts=PROMPTS, prompts_hash=PROMPTS_HASH,
        additional_development=earlier, batch="054",
        prior_captures=((transfer, interval.PROMPTS, interval.PROMPTS_HASH,
                         profile["earlier_transfer_manifest_sha256"]),),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    lock_cmd = commands.add_parser("lock", help="freeze coefficients and reference identities")
    replay_cmd = commands.add_parser("evaluate", help="execute the gate on fixed new contexts")
    for command in (lock_cmd, replay_cmd):
        command.add_argument("previous", type=Path)
        command.add_argument("earlier", type=Path)
        command.add_argument("transfer", type=Path)
    replay_cmd.add_argument("fresh", type=Path)
    replay_cmd.add_argument("profile", type=Path)
    replay_cmd.add_argument("--go-fixture", type=Path)
    args = parser.parse_args()
    if args.command == "lock":
        result = lock(args.previous, args.earlier, args.transfer)
    else:
        result = replay(args.previous, args.earlier, args.transfer, args.fresh, args.profile, args.go_fixture)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
