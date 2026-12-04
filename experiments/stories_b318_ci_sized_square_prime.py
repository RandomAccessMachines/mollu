"""Choose the least square-only CI prime meeting the frozen B317 clear guard."""

import argparse
from fractions import Fraction as F
import json
from math import prod

from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.projected_trace_storage_screen import prime64
from experiments.stories_b312_ci_precision_headroom import ceil_div, ceil_sqrt, upper2
from experiments.stories_b314_security_fairness import PRIME_LIMIT, ordinary_ceiling, packet, root_witness
from experiments.stories_b317_ci_preserved_scales import (
    LARGE_N, REPORT as B317, ROOT, ROOT_ORDER, compare_bounds, failed_guards, public_panels,
)


SPEC = ROOT / "research/batches/318-ci-sized-square-prime-spec.md"
REPORT = ROOT / "benchmarks/batch-318-ci-sized-square-prime-scout.json"
B317_SHA = "2724d7db4554b7422a4b730e7eee09e1439b4c92267a2da4183aa0dbb05b3db3"


def choose_square_prime(threshold, excluded):
    prime = threshold + (1 - threshold) % ROOT_ORDER
    rejected = []
    while prime < PRIME_LIMIT:
        if prime in excluded:
            rejected.append([prime, "already_in_basis"])
        elif prime64(prime):
            return prime, rejected
        else:
            rejected.append([prime, "composite"])
        prime += ROOT_ORDER
    raise ValueError("no supported prime reaches the square capacity")


def replay():
    require(file_sha256(B317) == B317_SHA, "B317 source receipt changed")
    old = strict_json(B317.read_bytes())
    require(old["failed_guards"] == [["public_1", "unrescaled_centered_square"]] and old["p"] == []
            and old["evaluation_key_bytes"] == 0, "B318 must start from the identified keyless B317 miss")
    q = old["q"].copy()
    panels, center = public_panels()
    scales = tuple(map(F, old["scale_tags"]))
    require(center == old["square_center"], "square center changed")
    square_effective_scale = max(scales[-2]**2, scales[-1])
    thresholds = {}
    for name in ("public_0", "public_1"):
        minimum2 = upper2(panels[name]["square"], (center,)) * (F(8, 3) * square_effective_scale)**2
        modulus = ceil_sqrt(minimum2)
        require((modulus - 1)**2 < minimum2 <= modulus**2, "invalid upward rounding of the modulus")
        thresholds[name] = {"minimum_q_square_squared_exact": str(minimum2), "minimum_integer_square_modulus": modulus}
    minimum = max(row["minimum_integer_square_modulus"] for row in thresholds.values())
    prefix = prod(q[:2])
    min_prime = ceil_div(minimum, prefix)
    require(prefix*(min_prime - 1) < minimum <= prefix*min_prime, "invalid prefix division rounding")
    square_prime, rejected = choose_square_prime(min_prime, set(q[:2] + q[3:]))
    q[2] = square_prime
    table = ordinary_ceiling(q, LARGE_N)
    frames = packet(LARGE_N, q, 2, 3)
    bounds = compare_bounds(panels, center, scales, q)
    failed = failed_guards(bounds)
    widths = [(prime - 1).bit_length() for prime in q]
    return {
        "schema": "mollu/b318-ci-sized-square-prime-scout/v1", "spec_sha256": file_sha256(SPEC),
        "b317_sha256": B317_SHA, "public_requirements": thresholds,
        "minimum_unconstrained_square_prime": min_prime, "smaller_eligible_grid_values_rejected": rejected,
        "q": q, "square_prime_delta_from_b317": q[2] - old["q"][2],
        "primitive_root_witnesses": [root_witness(p, ROOT_ORDER) for p in q], "p": [],
        "chart": old["chart"], "physical_drops_in_order": old["physical_drops_in_order"],
        "scale_tags": old["scale_tags"], "score_centers": old["score_center"], "square_center": center,
        "max_guard_bound_ratio_by_panel": {name: max(row.values(), key=lambda x: F(x["bound_ratio_squared"]))
                                          for name, row in bounds.items()},
        "failed_guards": failed, "ordinary_table_screen": table, "wire_prime_widths": widths,
        "projected_packet_bytes": frames, "evaluation_key_bytes": 0,
        "strict_ideal_admission": table["within_table_ceiling"] and not failed and
                                  frames == old["projected_packet_bytes"] and widths == old["wire_prime_widths"],
        "native_execution": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(replay(), sort_keys=True, indent=2) + "\n"
    if args.verify:
        require(REPORT.read_text() == rendered, "archived B318 scout changed")
        print(f"Verified {REPORT.relative_to(ROOT)}")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
