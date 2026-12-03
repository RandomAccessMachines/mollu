"""Check the prospectively fixed cubic gate on a second encrypted cohort."""

import argparse
import json
from pathlib import Path

from experiments.replay_stories_cubic import B097, replay
from experiments.stories_cubic_joint_noise import (
    TORUS, acceptance, exact_clear_budget, observed_lane_caps, projected_sweep, read_inputs,
)
from experiments.stories_masked_multivalue import B094, digest, emit


SOURCE = Path(__file__)
B100 = B097.parent / "batch-100-cubic-fresh-masks-raw.json"


def cohort(source, first, fixture):
    if first["binary_sha256"] != source["binary_sha256"]:
        raise ValueError("fresh cohort did not use the same executable")

    def hashes(raw, key):
        if key == "keys":
            return {arm["key_sha256"] for arm in raw["arms"]}
        return {o["input_sha256"] for arm in raw["arms"] for o in arm["observations"]}

    if any(hashes(first, key) & hashes(source, key) for key in ("keys", "inputs")):
        raise ValueError("fresh cohort repeated a key or input ciphertext")
    cases = {}
    for arm in source["arms"]:
        if arm["degree"] != 1024:
            continue
        maxima = [0]*4
        for o in arm["observations"]:
            for k, (phase, word, shift) in enumerate(zip(o["sample_phases"], o["table_words"], fixture["torus_shifts"], strict=True)):
                residual = abs(phase-(word << shift))
                if residual >= TORUS//4:
                    raise ValueError("decoded word escapes the defined guard")
                maxima[k] = max(maxima[k], residual)
        cases[f"draw{arm['draw']}-{arm['digits']}"] = maxima
    return cases


def report(raw_path, b099_path, checkpoint=None, expected=None):
    sources, _ = read_inputs()
    fixture_path = Path(str(B097)+"-fixture.json")
    current = json.loads(raw_path.read_bytes())
    masks = replay(fixture_path, raw_path, Path(str(B094)+"-fixture.json"))
    prior = json.loads(b099_path.read_bytes())
    caps, gains, _ = observed_lane_caps(sources["fixture"], sources["raw"])
    if prior["lane_caps_torus_words"] != caps:
        raise ValueError("wrong frozen B099 lane budget")
    current_caps = cohort(current, sources["raw"], sources["fixture"])
    budget = exact_clear_budget(sources["b098"]["exact_budget"])
    if checkpoint is None:
        projected = expected["projected"]
    else:
        projected = projected_sweep(checkpoint, sources["b089"], current_caps, gains)
    conditions = acceptance(projected, current_caps, gains, budget)
    results = {}
    for arm in masks["arms"]:
        if arm["degree"] != 1024:
            continue
        name = f"draw{arm['draw']}-{arm['digits']}"
        passes = {
            "finite_features": arm["sampled_model_pairs_pass"],
            "ten_address_steps": arm["max_displacement_in_coarse_addresses"] <= 10,
            "projected_margin": conditions[name]["passes_conditional_gate"],
        }
        results[name] = {
            **conditions[name], "maximum_address_displacement": arm["max_displacement_in_coarse_addresses"],
            "maximum_feature_error": max(o["combined_feature_error"] for o in arm["model_pair_errors"]),
            "lane_caps_torus_words": current_caps[name], "observed_passes": passes,
            "passes_fresh_gate": all(passes.values()),
            "exceeds_prior_future_caps": any(a > b for a, b in zip(current_caps[name], caps["future_1024-2"], strict=True)),
        }
    return {
        "schema": "mollu/batch-100/fresh-masks/v1", "raw_sha256": digest(raw_path),
        "b099_sha256": digest(b099_path), "source_sha256": digest(SOURCE), "projected": projected,
        "results": results, "two_digit_primary_qualifies": all(results[f"draw{draw}-2"]["passes_fresh_gate"] for draw in (0, 1)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=B100)
    parser.add_argument("--b099", type=Path, default=B100.with_name("batch-099-cubic-joint-noise.json"))
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.checkpoint is None and args.verify is None:
        parser.error("supply the pinned checkpoint or an archive to verify")
    expected = json.loads(args.verify.read_bytes()) if args.verify else None
    result = report(args.raw, args.b099, args.checkpoint, expected)
    if args.verify:
        if result != expected:
            raise ValueError("fresh-mask receipt differs from replay")
        print("Batch 100 fresh-mask gate verified")
    else:
        emit(result)


if __name__ == "__main__":
    main()
