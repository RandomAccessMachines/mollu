"""Replay the frozen B268 live-chain failures at the exercised boundaries."""

import argparse
from base64 import b64decode
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from experiments.replay_b263_paired_head import exact_fixture
from experiments.stories_b219_small_field_receiver import fixture_bytes


HERE = Path(__file__).resolve().parents[1]
BENCH = HERE / "benchmarks"
EXPECTED = {"depth": "80b27fcfceb91f75baa40ef40c9495d451bb3528",
            "energy": "9b814682a7d82a8f9ddc568ed73feadbac2381b2",
            "attribution": "40d8f4f69cc5dfa352aedcd86912ac3cd8c1f3e8"}


def load(path):
    payload = path.read_bytes()

    def invalid(word):
        raise ValueError(f"invalid JSON number {word}")

    return json.loads(payload, parse_constant=invalid), sha256(payload).hexdigest()


def unpack(data, count):
    raw = b64decode(data, validate=True)
    assert len(raw) == 16 * count
    values = [complex(r, i) for r, i in struct.iter_unpack("<dd", raw)]
    assert all(math.isfinite(x.real) and math.isfinite(x.imag) for x in values)
    return values


def maximum(values, reference):
    return max(abs(a - b) for a, b in zip(values, reference, strict=True))


def close(checks, label, actual, absolute_tolerance=1e-10):
    recorded = checks[label]
    assert math.isfinite(recorded) and abs(actual - recorded) <= absolute_tolerance, (label, actual, recorded)


def mod1_replay(x, cosine, inverse, initial):
    a, b = 0.0, 0.0
    u = (x - 0.25) / 18
    for c in cosine[:0:-1]:
        a, b = c + 2*u*a - b, a
    y = cosine[0] + u*a - b
    for _ in range(3):
        initial *= initial
        y = 2*y*y - initial
    return sum(coef * y**k for k, coef in enumerate(inverse))


def state_targets(references, arm):
    stride = 32 if arm == "B" else 16
    for i in range(4096):
        q = i % stride
        f = (i // stride) % 64
        if stride == 16:
            yield complex(references[64*q+f], references[64*(q+16)+f])
        else:
            yield complex(references[64*q+f])


def energy_targets(references, arm):
    stride = 32 if arm == "B" else 16
    for i in range(4096):
        q = i % stride
        yield complex(references[q], references[q+16] if stride == 16 else 0)


def checked_arm(case, arm, res, energy, polynomials):
    label, states, timings, checks = (arm[k] for k in ("arm", "complex_binary64_le", "stages", "checks"))
    source = unpack(states["input_energy"], 4096)
    r = unpack(states["input_residual"], 4096)
    for j, name in enumerate(("prepared", "model")):
        for stage, errors in (("input_residual", maximum(r, state_targets(res[j], label))),
                              ("input_energy", maximum(source, energy_targets(energy[j], label)))):
            close(checks, stage+"_"+name, errors)
            assert errors <= 5e-4
    for k, stage in timings.items():
        assert stage["log_slots"] == 12 and stage["diagnostic_process_cpu_ns"] >= 0, k
    assert timings["evalmod"]["level"] == 9 and timings["cts"]["level"] == 21
    assert not arm["passed"] and "join" not in timings and "normalized" not in states

    cts = unpack(states["cts_normalized_full"], 8192)
    carries = [math.floor(x.real + .5) for x in cts]
    close(checks, "cts_carry", max(map(abs, carries)))
    close(checks, "cts_radius", maximum(cts, carries))
    close(checks, "cts_max_imaginary", max(abs(x.imag) for x in cts))
    assert max(map(abs, carries)) < 18 and maximum(cts, carries) < 1/8
    if case == "depth":
        assert "evalmod unexpected metadata" in arm["failed_checkpoint"] and "stc" not in timings
    else:
        cosine, inverse = ([float(Fraction(c)) for c in polynomials[k]]
                           for k in ("cosine_coefficients", "inverse_coefficients"))
        native = unpack(states["evalmod_normalized_full"], 8192)
        close(checks, "evalmod_native_vs_scalar", maximum(native, (
            mod1_replay(x.real, cosine, inverse, polynomials["sqrt_2pi"]) for x in cts)))
        assert timings["evalmod_drop_unused_level"]["level"] == 8 and timings["stc"]["level"] == 7
        added = maximum(unpack(states["refreshed_energy"], 4096), source)
        close(checks, "added_refresh_error", added)
        assert added > 5e-4 and "refresh added complex error" in arm["failed_checkpoint"]
    if case == "attribution":
        before, lifted = (unpack(states[k], 16384) for k in ("scale_down_phase_over_q0", "traced_lift_phase_over_q0"))
        assert all(x.imag == 0 for x in before+lifted)
        diff = [b.real-a.real for a, b in zip(before[::2], lifted[::2], strict=True)]
        close(checks, "trace_even_mod_q0_error", max(abs(x-round(x)) for x in diff))
        close(checks, "trace_odd_peak_over_q0", max(map(abs, lifted[1::2])))
        bit_reverse = [int(f"{i:012b}"[::-1], 2) for i in range(4096)]
        predicted = [lifted[h + 2*r] for h in (0, 8192) for r in bit_reverse]
        direct_error = maximum(cts, predicted)
        close(checks, "cts_vs_traced_lift", direct_error)
        assert checks["ring_up_original_units_error"] < 1e-8
        assert max(abs(x-round(x)) for x in diff) < 1e-8 and direct_error > 0.01
    return {"arm": label, "failed_checkpoint": arm["failed_checkpoint"], "checks": checks}


def checked_price(price, plan):
    assert price["q"] == plan["boot_q"] and price["p"] == [9007199252840449]
    assert math.prod(price["q"] + price["p"]) == int(price["qp_product"])
    assert price["ring_up_q_cap"] == price["dense_to_sparse_q_cap"] == 0
    assert price["ring_down_q_cap"] == 1 and price["sparse_to_dense_q_cap"] == len(price["q"]) - 1

    def bytes_at(level):
        return 16 * 16384 * (level + 1) * (level + 2)

    levels = [price[k] for k in ("ring_up_q_cap", "ring_down_q_cap", "dense_to_sparse_q_cap",
                                "sparse_to_dense_q_cap", "relin_q_cap")]
    levels += [entry["q_level"] for entry in price["galois_caps"].values()]
    assert sum(bytes_at(q) for q in levels) == price["full_bootstrap_bank_coefficient_bytes"] == 4461166592


def run():
    model, b170_hash = load(BENCH / "batch-170-residual-rms-fixture.json")
    native_plan, plan_hash = load(BENCH / "batch-268-live-normalization-profile.json")
    prepared = fixture_bytes()
    _, res, energy = exact_fixture(json.loads(prepared), model)
    rows = {}
    for tag, commit in EXPECTED.items():
        raw, digest = load(BENCH / f"batch-268-live-{tag}-raw.json")
        assert raw["schema"] == "mollu-b268-live-normalization-diagnostic-v1" and raw["status"] == "observed_gate_failure"
        assert raw["source"] == commit
        assert raw["fixture_sha256"] == sha256(prepared).hexdigest() and raw["b170_sha256"] == b170_hash
        assert raw["native_profile"] == native_plan and raw["native_profile_sha256"] == plan_hash
        checked_price(raw["priced_exposure"], native_plan)
        assert len(raw["draws"]) == 1
        draw, = raw["draws"]
        assert [a["arm"] for a in draw["arms"]] == ["B", "C"]
        assert draw["bootstrap_binary_size"] > raw["priced_exposure"]["full_bootstrap_bank_coefficient_bytes"]
        rows[tag] = {"source": raw["source"], "sha256": digest, "serialized_bootstrap_bank_bytes": draw["bootstrap_binary_size"],
                     "arms": [checked_arm(tag, a, res, energy, raw["polynomials"]) for a in draw["arms"]]}
    return {"runs": rows, "paired_qualified": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(run(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        assert result == (BENCH / "batch-268-live-normalization-replay.json").read_text()
    else:
        print(result, end="")
