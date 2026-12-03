"""Validate and summarize Batch 085's physical-slot error telescope."""

import argparse
import json
import math
from pathlib import Path

from experiments.stories_ffn_inherited_replay import ATTRIBUTION_LAYER_SOURCES, read_receipt, source_digest
from experiments.stories_ffn_single_query_replay import ROOT, require
from experiments.stories_first_layer_basis_replay import DEGREE, GATE, finite_nonnegative
from experiments.stories_first_layer_replay import ADJUSTED_Q, FIXTURE


TERMS = ("normalized_real", "normalized_imaginary", "gate_backend", "antiderivative_backend", "down_backend")
TOKENS = (128, 304, 340, 0)


def measure(entry):
    peak, rms, at_peak = (entry[k] for k in ("maximum", "rms", "signed_at_output_maximum"))
    require(finite_nonnegative(peak) and finite_nonnegative(rms) and rms <= peak + 1e-15
            and math.isfinite(at_peak) and abs(at_peak) <= peak + 1e-15, "invalid term or output norm")
    return peak, rms, at_peak


def replay(path, process, *, check_source):
    run, receipt, _, _ = read_receipt(path, process, "qualification", "085", fixture=FIXTURE,
                                      degree=DEGREE, primes=ADJUSTED_Q)
    command = [".check/b085/quantized.test", "-test.v", "-test.run", "^TestBatch085LayerAttribution$"]
    require(run["schema"] == "mollu/batch-085/layer-attribution/v1"
            and json.loads(process.read_bytes())["command"] == command, "unexpected attribution runner")
    if check_source:
        require(run["source_sha256"] == source_digest(ATTRIBUTION_LAYER_SOURCES), "attribution source changed")
    samples = run["samples"]
    expected_roster = [(draw, token) for draw in range(2) for token in TOKENS]
    require([(s["draw"], s["token"]) for s in samples] == expected_roster, "incomplete attribution roster")
    ids = {bytes.fromhex(s["input_sha256"]) for s in samples}
    require(len(ids) == len(expected_roster) and all(len(i) == 32 for i in ids), "missing fresh inputs")
    records = []
    for sample in samples:
        require(sample["physical_slots"] == DEGREE//2 and 0 <= sample["worst_slot"] < DEGREE//2
                and all(finite_nonnegative(sample[k]) and sample[k] <= 1e-10
                        for k in ("oracle_delta", "telescoping_residual")), "gate or physical oracle changed")
        require(tuple(m["name"] for m in sample["errors"]) == TERMS, "error contributions missing or reordered")
        terms = dict(zip(TERMS, map(measure, sample["errors"]), strict=True))
        peak, rms, at_peak = measure(sample["output"])
        cleaned, _, cleaned_at_peak = measure(sample["without_imaginary_handoff_model"])
        require(abs(sum(m[2] for m in terms.values())-at_peak) <= 1e-10
                and abs(at_peak-terms["normalized_imaginary"][2]-cleaned_at_peak) <= 1e-10,
                "signed residual telescope does not reconstruct the worst-slot error")
        records.append(dict(draw=sample["draw"], token=sample["token"], actual_max=peak, actual_rms=rms,
                            real_error_at_worst_slot=at_peak, without_imaginary_max=cleaned,
                            largest_term_by_rms=max(terms, key=lambda k: terms[k][1]),
                            largest_term_at_worst_slot=max(terms, key=lambda k: abs(terms[k][2])),
                            terms={k: dict(maximum=m[0], rms=m[1], signed_at_output_maximum=m[2])
                                   for k, m in terms.items()}))
    return dict(schema="mollu/batch-085/layer-attribution-replay/v1", receipt_sha256=receipt,
                diagnostic_draws=2, output_gate=GATE, actual_violations=sum(r["actual_max"] > GATE for r in records),
                modeled_violations_with_real_handoff=sum(r["without_imaginary_max"] > GATE for r in records),
                max_oracle_delta=max(s["oracle_delta"] for s in samples),
                max_telescoping_residual=max(s["telescoping_residual"] for s in samples), records=records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stem = ROOT / "benchmarks/batch-085-layer-attribution"
    parser.add_argument("--result", type=Path, default=Path(f"{stem}.json"))
    parser.add_argument("--process", type=Path, default=Path(f"{stem}-process.json"))
    parser.add_argument("--check-current-sources", action="store_true")
    a = parser.parse_args()
    print(json.dumps(replay(a.result, a.process, check_source=a.check_current_sources), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
