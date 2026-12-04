"""Reconstruct the logical CKKS energy directly from captured normalized CtS."""

import base64
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import sys

import numpy as np

from experiments.execution_provenance import require, strict_json


Q0, Q1, N = 36028797017456641, 9007199253921793, 8192
DELTA = 7 * 2**102 / Q1
SLOTS = N // 2


def decode(state):
    values = np.frombuffer(base64.b64decode(state, validate=True), dtype="<c16")
    require(np.all(np.isfinite(values)), "nonfinite captured complex coordinate")
    return values


def independent_cts(arm, qdiff):
    states = arm["complex_binary64_le"]
    inp = decode(states["input_energy"])
    cts = decode(states["cts_normalized_full"])
    require(len(inp) == SLOTS and len(cts) == N, "expected 4096 energy slots and 8192 repacked coefficients")
    cts_stage = arm["stages"]["cts"]
    require(cts_stage["n"] == 2 * N and cts_stage["log_slots"] == 12, "expected larger-ring sparse CtS layout")
    idx = np.array([(pow(5, j, 2 * N) - 1) // 2 for j in range(SLOTS)])
    twist = np.exp(1j * np.pi * np.arange(N) / N)
    full = np.zeros(N, dtype=np.complex128)
    full[idx], full[N - 1 - idx] = inp, np.conj(inp)
    reference = np.fft.fft(full) / (N * twist)
    require(np.max(np.abs(reference.imag)) < 1e-14, "original CKKS coefficient extraction must be real")
    reference = reference.real * (2 * DELTA / Q0)
    frac = cts.real - np.round(cts.real)
    radius = float(np.max(np.abs(frac + 1j * cts.imag)))
    require(isclose(radius, arm["checks"]["cts_radius"], abs_tol=1e-12), "archived CtS radius differs")
    rev = np.array([int(format(i, "012b")[::-1], 2) for i in range(SLOTS)])

    def coefficient_order(words):
        result = np.zeros(N, dtype=words.dtype)
        result[rev], result[SLOTS + rev] = words[:SLOTS], words[SLOTS:]
        return result

    def to_slots(coefficients):
        return (N * np.fft.ifft(coefficients * twist))[idx] * (Q0 / (2 * DELTA))

    physical = coefficient_order(frac)
    reconstructed = to_slots(physical)
    d = physical - reference
    report = {"arm": arm["arm"], "max_phase_coordinate_error_before_evalmod": float(np.max(np.abs(d))),
              "reference_phase_radius": float(np.max(np.abs(reference))), "phase_error_rms": float(np.sqrt(np.mean(d**2))),
              "perfect_evalmod_and_stc_max_complex_error_from_actual_cts": float(np.max(np.abs(reconstructed - inp))),
              "dc_imag_actual_and_expected": [float(physical[SLOTS]), float(reference[SLOTS])],
              "dc_real_actual_and_expected": [float(physical[0]), float(reference[0])]}
    if "traced_lift_phase_over_q0" in states:
        scaled = decode(states["scale_down_phase_over_q0"])
        lifted = decode(states["traced_lift_phase_over_q0"])
        require(len(scaled) == len(lifted) == 2 * N, "incomplete trusted lifted coefficient arrays")
        require(np.all(scaled.imag == 0) and np.all(lifted.imag == 0), "trusted coefficient arrays must be real")
        even = lifted.real[::2]
        diff = even - scaled.real[::2]
        trusted = {
            "trace_even_mod_q0_error": float(np.max(np.abs(diff - np.round(diff)))),
            "trace_odd_peak_over_q0": float(np.max(np.abs(lifted.real[1::2]))),
            "cts_vs_traced_lift": float(np.max(np.abs(coefficient_order(cts) - even))),
        }
        for name, value in trusted.items():
            require(isclose(value, arm["checks"][name], abs_tol=1e-15), f"archived {name} differs")
        report.update(trusted)
        ideal = to_slots(even - np.round(even))
        report["perfect_cts_evalmod_and_stc_from_traced_lift_max_error"] = float(np.max(np.abs(ideal - inp)))
    if "refreshed_energy" in states:
        actual = decode(states["refreshed_energy"])
        after_evalmod = decode(states["evalmod_normalized_full"])
        require(len(actual) == SLOTS and len(after_evalmod) == N, "incomplete normalized EvalMod or energy readout")
        evalmod_reconstructed = to_slots(coefficient_order(after_evalmod) / qdiff)
        actual_error = float(np.max(np.abs(actual - inp)))
        require(isclose(actual_error, arm["checks"]["added_refresh_error"], abs_tol=1e-12), "archived StC error differs")
        report.update({
            "actual_stc_vs_input_max": actual_error,
            "actual_stc_vs_ideal_stc_from_actual_evalmod_max": float(np.max(np.abs(actual - evalmod_reconstructed))),
            "actual_evalmod_vs_ideal_mod1_before_stc_amplitude": float(np.max(np.abs(after_evalmod - qdiff * frac))),
            "actual_evalmod_minus_ideal_slot_impact_if_stc_exact": float(np.max(np.abs(evalmod_reconstructed - reconstructed))),
            "actual_stc_vs_ideal_both_from_actual_cts_max": float(np.max(np.abs(actual - reconstructed))),
        })
    return report


def main(path):
    data = path.read_bytes()
    raw = strict_json(data)
    require(raw["schema"] == "mollu-b268-live-normalization-diagnostic-v1", "B268 live schema changed")
    require(raw["priced_exposure"]["q"][:2] == [Q0, Q1], "ordered basis prefix differs")
    qdiff = raw["polynomials"]["qdiff"]
    require(isclose(qdiff, Q0 / 2**55, abs_tol=2**-52), "unexpected EvalMod QDiff")
    return {"source": raw["source"], "raw_sha256": sha256(data).hexdigest(), "numpy": np.__version__,
            "analysis": [independent_cts(arm, qdiff) for draw in raw["draws"] for arm in draw["arms"]]}


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1])), indent=2, sort_keys=True))
