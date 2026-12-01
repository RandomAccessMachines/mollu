"""Calibrate public catalog inputs from a recorded CKKS comparison."""

import argparse
import json
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from pathlib import Path
from statistics import median


UNITS_PER_SLOT = 10**12


def calibration_cases(report):
    budget = int((report["tested_absolute_error_tolerance"] * UNITS_PER_SLOT).to_integral_value(rounding=ROUND_FLOOR))
    for workload in report["workloads"]:
        entries = []
        for cut in workload["all_cuts"]:
            if cut["cut_after_factors"] != "111":
                continue
            costs = [
                sample["wall_ns"]
                for sample in workload["interleaved_samples"]
                if sample["cut_after_factors"] == "111" and sample["mode"] == cut["mode"] and sample["scope"] == "retained"
            ]
            if not costs:
                raise ValueError(f"missing timed case for {workload['shape']}/{cut['mode']}")
            recorded = max(cut["max_equal_level_error"], cut["max_retained_level_error"])
            error = int((recorded * UNITS_PER_SLOT).to_integral_value(rounding=ROUND_CEILING))
            entries.append({
                "name": cut["mode"],
                "errorUnits": error,
                "level": cut["modeled_costs"]["retained_level"],
                "medianNs": int(median(costs)),
            })
        for depth in (2, 3, 4):
            yield {"name": f"{workload['shape']}/sampled/min-{depth}", "errorBudget": budget, "minLevel": depth, "modes": entries}
        # No proposal yet has a certified domain, output error and cryptographic profile.
        yield {"name": f"{workload['shape']}/certified/min-2", "errorBudget": budget, "minLevel": 2, "modes": []}


def expected(case):
    feasible = [
        mode for mode in case["modes"]
        if mode["level"] >= case["minLevel"] and mode["errorUnits"] <= case["errorBudget"]
    ]
    cheapest = min(feasible, key=lambda mode: mode["medianNs"], default=None)
    return {"case": case["name"], "selected": cheapest["name"] if cheapest else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--lean", type=Path, help="compare a Lean replay against the exact CPU-derived catalog")
    args = parser.parse_args()
    report = json.loads(args.report.read_text(), parse_float=Decimal)
    cases = list(calibration_cases(report))
    if args.lean is None:
        print(json.dumps(cases, indent=2))
    else:
        predictions = [expected(case) for case in cases]
        if json.loads(args.lean.read_text()) != predictions:
            raise SystemExit("Lean and Python mode selection disagree")
        print(json.dumps(predictions, indent=2))


if __name__ == "__main__":
    main()
